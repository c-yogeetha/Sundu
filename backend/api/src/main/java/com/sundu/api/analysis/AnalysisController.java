package com.sundu.api.analysis;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sundu.api.auth.*;
import com.sundu.api.tank.*;
import com.sundu.api.media.VideoProbeService;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.client.RestClient;
import org.springframework.web.server.ResponseStatusException;
import java.math.BigDecimal;
import java.nio.file.*;
import java.time.Instant;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;

@RestController @RequestMapping("/api/analyses")
public class AnalysisController {
 private static final long MAX_BYTES=50L*1024*1024;
 private final AnalysisRepository analyses; private final TankRepository tanks; private final UserRepository users; private final ObjectMapper mapper; private final VideoProbeService videoProbe; private final Path storage; private final long quota; private final RestClient worker; private final String workerMode; private final String storageMode; private final String workerApiToken;
 private final Map<UUID,ArrayDeque<Instant>> recentUploads=new ConcurrentHashMap<>();
 private final Map<UUID,Object> uploadLocks=new ConcurrentHashMap<>();
 public AnalysisController(AnalysisRepository a,TankRepository t,UserRepository u,ObjectMapper m,VideoProbeService videoProbe,@Value("${sundu.storage.root:./storage}") String root,@Value("${sundu.storage.quota-bytes:524288000}") long quota,@Value("${sundu.worker.url:http://localhost:8001}") String workerUrl,@Value("${sundu.worker.mode:http}") String workerMode,@Value("${sundu.storage.mode:local}") String storageMode,@Value("${sundu.worker.api-token:}") String workerApiToken){if("http".equalsIgnoreCase(workerMode)&&(workerApiToken==null||workerApiToken.isBlank()))throw new IllegalStateException("SUNDU_WORKER_API_TOKEN is required when WORKER_MODE=http");this.analyses=a;this.tanks=t;this.users=u;this.mapper=m;this.videoProbe=videoProbe;this.storage=Path.of(root).toAbsolutePath().normalize();this.quota=quota;this.worker=RestClient.builder().baseUrl(workerUrl).build();this.workerMode=workerMode;this.storageMode=storageMode;this.workerApiToken=workerApiToken;}
 public record UploadResponse(UUID analysisId,String status,int progress,String message){}
 @PostMapping(consumes=MediaType.MULTIPART_FORM_DATA_VALUE)
 ResponseEntity<?> upload(@RequestPart("file") MultipartFile file,@RequestPart("tankId") String tankId,@RequestPart("viewType") String viewType,@RequestPart(value="fishName",required=false) String fishName,@RequestPart(value="seenBefore",required=false) String seenBefore,Authentication auth)throws Exception{
  if(!"local".equalsIgnoreCase(storageMode))throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Not found");
  CurrentUser current=(CurrentUser)auth.getPrincipal();
  if(file.isEmpty()||file.getSize()==0)throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"The selected video is empty");
  if(file.getSize()>MAX_BYTES)throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE,"Videos must be 50 MB or smaller");
  String original=safeOriginalFilename(file.getOriginalFilename());
  String ext=original.toLowerCase(Locale.ROOT).substring(original.lastIndexOf('.')+1);
  if(!Set.of("mp4","mov","webm").contains(ext))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Supported formats are MP4, MOV and WebM");
  if(viewType==null||!Set.of("side","top").contains(viewType))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"View type must be side or top");
  String normalizedFishName=fishName==null?null:fishName.trim();
  if(normalizedFishName!=null&&normalizedFishName.isEmpty())normalizedFishName=null;
  if(normalizedFishName!=null&&normalizedFishName.length()>80)throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Fish name must be 80 characters or fewer");
  boolean hasSeenBefore=false;
  if(seenBefore!=null&&!seenBefore.isBlank()){
   if(!"true".equalsIgnoreCase(seenBefore.trim())&&!"false".equalsIgnoreCase(seenBefore.trim()))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Have you analysed this fish before? Choose yes or no");
   hasSeenBefore=Boolean.parseBoolean(seenBefore.trim());
  }
  UUID tid;try{tid=UUID.fromString(tankId);}catch(Exception e){throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Choose a valid tank");}
  Tank tank=tanks.findByIdAndUserId(tid,current.id()).orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND,"Tank not found"));
  // This endpoint is local-storage-only. Serialize same-account multipart uploads within
  // this API process so two requests cannot both pass quota using the same stored-byte total.
  Object uploadLock=uploadLocks.computeIfAbsent(current.id(),ignored->new Object());
  synchronized(uploadLock){
   long used=analyses.sumFileSizeBytesByUserId(current.id());
   if(used+file.getSize()>quota)throw new ResponseStatusException(HttpStatus.INSUFFICIENT_STORAGE,"Your video storage quota is full. Permanently remove an older clip first.");
   checkRateLimit(current.id());
   Files.createDirectories(storage);
   String stored=UUID.randomUUID()+"."+ext;
   Path target=storage.resolve(stored).normalize();
   if(!target.startsWith(storage))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Invalid file path");
   try{file.transferTo(target);}catch(Exception exception){cleanupLocalFile(target,exception);throw exception;}
   BigDecimal duration;
   try{duration=videoProbe.probeDuration(target);}catch(Exception exception){
    cleanupLocalFile(target,exception);
    throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"This video could not be read. Try a valid MP4, MOV or WebM clip.",exception);
   }
   if(duration.compareTo(BigDecimal.ZERO)<=0||duration.compareTo(BigDecimal.valueOf(60))>0){
    cleanupLocalFile(target,null);
    throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Videos must be longer than zero and no more than 60 seconds");
   }
   Analysis a;
   try{
    User owner=users.findById(current.id()).orElseThrow(()->new ResponseStatusException(HttpStatus.UNAUTHORIZED));
    a=analyses.save(new Analysis(owner,tank,original,stored,viewType,normalizedFishName,hasSeenBefore,duration,file.getSize()));
   }catch(RuntimeException exception){
    cleanupLocalFile(target,exception);
    throw exception;
   }
   // In local Docker Compose mode the Python daemon claims this durable PostgreSQL
   // queue directly. Keep HTTP dispatch only for an explicitly selected legacy worker.
   if("http".equalsIgnoreCase(workerMode)){
    try{Map<String,Object> payload=Map.of("jobId",a.id.toString(),"videoPath",target.toString(),"viewType",viewType,"tankInfo",Map.of("tankName",tank.name,"fishCount",tank.fishCount));worker.post().uri("/jobs").header("X-Worker-Token",workerApiToken).contentType(MediaType.APPLICATION_JSON).body(payload).retrieve().toBodilessEntity();}
    catch(Exception e){a.status="FAILED";a.errorMessage="The analysis service is temporarily unavailable";a.updatedAt=Instant.now();analyses.save(a);}
   }
   return ResponseEntity.accepted().body(new UploadResponse(a.id,a.status,a.progress,"Video received. Analysis job created."));
  }
 }
 @GetMapping ResponseEntity<?> list(Authentication auth){CurrentUser u=(CurrentUser)auth.getPrincipal();return ResponseEntity.ok(analyses.findAllByUserIdAndStatusNotOrderByCreatedAtDesc(u.id(),"DELETED").stream().map(this::summary).toList());}
 @GetMapping("/{id}") ResponseEntity<?> status(@PathVariable UUID id,Authentication auth){Analysis a=owned(id,auth);if("DELETED".equals(a.status))throw new ResponseStatusException(HttpStatus.GONE,"This video is in the recycle bin");if("http".equalsIgnoreCase(workerMode)){try{JsonNode n=worker.get().uri("/jobs/{id}",id).header("X-Worker-Token",workerApiToken).retrieve().body(JsonNode.class);if(n!=null){a.status=n.path("status").asText(a.status);a.progress=n.path("progress").asInt(a.progress);if(n.has("error"))a.errorMessage=n.path("error").asText();if(n.has("result"))a.resultJson=n.path("result").toString();a.updatedAt=Instant.now();analyses.save(a);}}catch(Exception ignored){}}
  return ResponseEntity.ok(Map.of("id",a.id,"status",a.status,"progress",a.progress,"error",a.errorMessage==null?"":a.errorMessage,"resultAvailable",a.resultJson!=null));}
 @GetMapping("/{id}/video")
 ResponseEntity<FileSystemResource> localVideo(@PathVariable UUID id, Authentication auth) throws java.io.IOException {
  if (!"local".equalsIgnoreCase(storageMode)) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Not found");
  Analysis a = owned(id, auth);
  if ("DELETED".equals(a.status)) throw new ResponseStatusException(HttpStatus.GONE, "This video is in the recycle bin");
  Path video = storage.resolve(a.storedFilename).normalize();
  if (!video.startsWith(storage) || !Files.isRegularFile(video)) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Video not found");
  String contentType = switch (a.storedFilename.substring(a.storedFilename.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT)) {
   case "mp4" -> "video/mp4";
   case "mov" -> "video/quicktime";
   case "webm" -> "video/webm";
   default -> "application/octet-stream";
  };
  return ResponseEntity.ok()
   .contentType(MediaType.parseMediaType(contentType))
   .contentLength(Files.size(video))
   .header(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.inline().filename(a.originalFilename).build().toString())
   .body(new FileSystemResource(video));
 }
 @GetMapping("/{id}/result") ResponseEntity<?> result(@PathVariable UUID id,Authentication auth){Analysis a=owned(id,auth);if("DELETED".equals(a.status))throw new ResponseStatusException(HttpStatus.GONE,"This video is in the recycle bin");if(a.resultJson==null)throw new ResponseStatusException(HttpStatus.CONFLICT,"Analysis result is not ready yet");try{return ResponseEntity.ok(mapper.readTree(a.resultJson));}catch(Exception e){throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR,"Stored result could not be read");}}
 private Analysis owned(UUID id,Authentication auth){CurrentUser u=(CurrentUser)auth.getPrincipal();return analyses.findByIdAndUserId(id,u.id()).orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND));}
 private static void cleanupLocalFile(Path path,Throwable original){
  try{Files.deleteIfExists(path);}catch(Exception cleanupFailure){if(original!=null)original.addSuppressed(cleanupFailure);}
 }
 private static String safeOriginalFilename(String supplied){
  String value=Optional.ofNullable(supplied).orElse("video").replace('\\','/');
  int slash=value.lastIndexOf('/');
  value=value.substring(slash+1).replaceAll("[\\p{Cntrl}]", "").trim();
  if(value.isBlank())value="video";
  int dot=value.lastIndexOf('.');
  String extension=dot>0?value.substring(dot):"";
  String base=dot>0?value.substring(0,dot):value;
  int maxBaseLength=255-extension.length();
  if(maxBaseLength<1)throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"The video filename is too long");
  if(base.length()>maxBaseLength)base=base.substring(0,maxBaseLength);
  return base+extension;
 }
 private Map<String,Object> summary(Analysis a){return Map.of("id",a.id,"filename",a.originalFilename,"tankId",a.tankId,"viewType",a.viewType,"status",a.status,"progress",a.progress,"createdAt",a.createdAt.toString());}
 private void checkRateLimit(UUID id){ArrayDeque<Instant> q=recentUploads.computeIfAbsent(id,k->new ArrayDeque<>());synchronized(q){Instant cutoff=Instant.now().minusSeconds(600);while(!q.isEmpty()&&q.peekFirst().isBefore(cutoff))q.removeFirst();if(q.size()>=5)throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS,"Please wait before uploading another video");q.addLast(Instant.now());}}
}
