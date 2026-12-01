package com.sundu.api.analysis;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sundu.api.auth.*;
import com.sundu.api.tank.*;
import jakarta.validation.constraints.NotBlank;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.client.RestClient;
import org.springframework.web.server.ResponseStatusException;
import java.io.*;
import java.math.BigDecimal;
import java.nio.file.*;
import java.time.Instant;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;

@RestController @RequestMapping("/api/analyses")
public class AnalysisController {
 private static final long MAX_BYTES=50L*1024*1024;
 private final AnalysisRepository analyses; private final TankRepository tanks; private final UserRepository users; private final ObjectMapper mapper; private final Path storage; private final long quota; private final RestClient worker;
 private final Map<UUID,ArrayDeque<Instant>> recentUploads=new ConcurrentHashMap<>();
 public AnalysisController(AnalysisRepository a,TankRepository t,UserRepository u,ObjectMapper m,@Value("${sundu.storage.root:./storage}") String root,@Value("${sundu.storage.quota-bytes:524288000}") long quota,@Value("${sundu.worker.url:http://localhost:8001}") String workerUrl){this.analyses=a;this.tanks=t;this.users=u;this.mapper=m;this.storage=Path.of(root).toAbsolutePath().normalize();this.quota=quota;this.worker=RestClient.builder().baseUrl(workerUrl).build();}
 public record UploadResponse(UUID analysisId,String status,int progress,String message){}
 @PostMapping(consumes=MediaType.MULTIPART_FORM_DATA_VALUE)
 ResponseEntity<?> upload(@RequestPart("file") MultipartFile file,@RequestPart("tankId") String tankId,@RequestPart("viewType") String viewType,@RequestPart(value="fishName",required=false) String fishName,@RequestPart(value="seenBefore",required=false) String seenBefore,Authentication auth)throws Exception{
  CurrentUser current=(CurrentUser)auth.getPrincipal();
  if(file.isEmpty()||file.getSize()==0)throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"The selected video is empty");
  if(file.getSize()>MAX_BYTES)throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE,"Videos must be 50 MB or smaller");
  String original=Optional.ofNullable(file.getOriginalFilename()).orElse("video");String ext=original.toLowerCase(Locale.ROOT).substring(original.lastIndexOf('.')+1);
  if(!Set.of("mp4","mov","webm").contains(ext))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Supported formats are MP4, MOV and WebM");
  if(!Set.of("side","top").contains(viewType))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"View type must be side or top");
  UUID tid;try{tid=UUID.fromString(tankId);}catch(Exception e){throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Choose a valid tank");}
  Tank tank=tanks.findByIdAndUserId(tid,current.id()).orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND,"Tank not found"));
  long used=analyses.findAllByUserIdOrderByCreatedAtDesc(current.id()).stream().filter(x->!"DELETED".equals(x.status)).mapToLong(x->x.fileSizeBytes).sum();if(used+file.getSize()>quota)throw new ResponseStatusException(HttpStatus.INSUFFICIENT_STORAGE,"Your video storage quota is full. Delete an older clip first.");
  checkRateLimit(current.id());
  Files.createDirectories(storage);String stored=UUID.randomUUID()+"."+ext;Path target=storage.resolve(stored).normalize();if(!target.startsWith(storage))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Invalid file path");file.transferTo(target);
  BigDecimal duration;try{duration=probeDuration(target);}catch(Exception e){Files.deleteIfExists(target);throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"This video could not be read. Try a valid MP4, MOV or WebM clip.");}
  if(duration.compareTo(BigDecimal.ZERO)<=0||duration.compareTo(BigDecimal.valueOf(60))>0){Files.deleteIfExists(target);throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Videos must be longer than zero and no more than 60 seconds");}
  User owner=users.findById(current.id()).orElseThrow();Analysis a=analyses.save(new Analysis(owner,tank,original,stored,viewType,fishName==null||fishName.isBlank()?null:fishName.trim(),Boolean.parseBoolean(seenBefore),duration,file.getSize()));
  try{Map<String,Object> payload=Map.of("jobId",a.id.toString(),"videoPath",target.toString(),"viewType",viewType,"tankInfo",Map.of("tankName",tank.name,"fishCount",tank.fishCount));worker.post().uri("/jobs").contentType(MediaType.APPLICATION_JSON).body(payload).retrieve().toBodilessEntity();}
  catch(Exception e){a.status="FAILED";a.errorMessage="The analysis service is temporarily unavailable";a.updatedAt=Instant.now();analyses.save(a);}
  return ResponseEntity.accepted().body(new UploadResponse(a.id,a.status,a.progress,"Video received. Analysis job created."));
 }
 @GetMapping ResponseEntity<?> list(Authentication auth){CurrentUser u=(CurrentUser)auth.getPrincipal();return ResponseEntity.ok(analyses.findAllByUserIdOrderByCreatedAtDesc(u.id()).stream().map(this::summary).toList());}
 @GetMapping("/{id}") ResponseEntity<?> status(@PathVariable UUID id,Authentication auth){Analysis a=owned(id,auth);try{JsonNode n=worker.get().uri("/jobs/{id}",id).retrieve().body(JsonNode.class);if(n!=null){a.status=n.path("status").asText(a.status);a.progress=n.path("progress").asInt(a.progress);if(n.has("error"))a.errorMessage=n.path("error").asText();if(n.has("result"))a.resultJson=n.path("result").toString();a.updatedAt=Instant.now();analyses.save(a);return ResponseEntity.ok(Map.of("id",a.id,"status",a.status,"progress",a.progress,"error",a.errorMessage==null?"":a.errorMessage,"resultAvailable",a.resultJson!=null));}}catch(Exception ignored){}
  return ResponseEntity.ok(Map.of("id",a.id,"status",a.status,"progress",a.progress,"error",a.errorMessage==null?"":a.errorMessage,"resultAvailable",a.resultJson!=null));}
 @GetMapping("/{id}/result") ResponseEntity<?> result(@PathVariable UUID id,Authentication auth){Analysis a=owned(id,auth);if(a.resultJson==null)throw new ResponseStatusException(HttpStatus.CONFLICT,"Analysis result is not ready yet");try{return ResponseEntity.ok(mapper.readTree(a.resultJson));}catch(Exception e){throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR,"Stored result could not be read");}}
 private Analysis owned(UUID id,Authentication auth){CurrentUser u=(CurrentUser)auth.getPrincipal();return analyses.findByIdAndUserId(id,u.id()).orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND));}
 private Map<String,Object> summary(Analysis a){return Map.of("id",a.id,"filename",a.originalFilename,"tankId",a.tank.id,"viewType",a.viewType,"status",a.status,"progress",a.progress,"createdAt",a.createdAt.toString());}
 private BigDecimal probeDuration(Path p)throws Exception{Process process=new ProcessBuilder("ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",p.toString()).redirectErrorStream(true).start();if(!process.waitFor(12,java.util.concurrent.TimeUnit.SECONDS)){process.destroyForcibly();throw new IOException("ffprobe timed out");}String out=new String(process.getInputStream().readAllBytes());if(process.exitValue()!=0)throw new IOException("ffprobe failed");return new BigDecimal(out.trim());}
 private void checkRateLimit(UUID id){ArrayDeque<Instant> q=recentUploads.computeIfAbsent(id,k->new ArrayDeque<>());synchronized(q){Instant cutoff=Instant.now().minusSeconds(600);while(!q.isEmpty()&&q.peekFirst().isBefore(cutoff))q.removeFirst();if(q.size()>=5)throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS,"Please wait before uploading another video");q.addLast(Instant.now());}}
}
