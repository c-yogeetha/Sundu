package com.sundu.api.analysis;
import com.sundu.api.auth.User;
import com.sundu.api.tank.Tank;
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
@Entity @Table(name="analyses")
public class Analysis {
 @Id public UUID id;
 @ManyToOne(fetch=FetchType.LAZY,optional=false) @JoinColumn(name="user_id") public User user;
 @ManyToOne(fetch=FetchType.LAZY,optional=false) @JoinColumn(name="tank_id") public Tank tank;
 @Column(name="tank_id",insertable=false,updatable=false,nullable=false) public UUID tankId;
 @Column(name="original_filename",nullable=false) public String originalFilename;
 @Column(name="stored_filename",nullable=false,unique=true) public String storedFilename;
 @Column(name="view_type",nullable=false) public String viewType;
 @Column(name="fish_name") public String fishName;
 @Column(name="seen_before",nullable=false) public boolean seenBefore;
 @Column(nullable=false) public String status;
 @Column(nullable=false) public int progress;
 @Column(name="attempt_count",nullable=false) public int attemptCount;
 @Column(name="duration_seconds") public BigDecimal durationSeconds;
 @Column(name="file_size_bytes",nullable=false) public long fileSizeBytes;
 @Column(name="error_message") public String errorMessage;
 @Column(name="result_json",columnDefinition="text") public String resultJson;
 @Column(name="created_at",nullable=false) public Instant createdAt;
 @Column(name="updated_at",nullable=false) public Instant updatedAt;
 @Column(name="upload_expires_at") public Instant uploadExpiresAt;
 @Column(name="deleted_at") public Instant deletedAt;
 @Column(name="purge_at") public Instant purgeAt;
 @Column(name="deleted_from_status",length=16) public String deletedFromStatus;
 @Column(name="annotated_object_key") public String annotatedObjectKey;
 protected Analysis(){}
 public Analysis(User user,Tank tank,String original,String stored,String view,String fishName,boolean seen,BigDecimal duration,long size){this(user,tank,original,stored,view,fishName,seen,duration,size,"QUEUED");}
 public Analysis(User user,Tank tank,String original,String stored,String view,String fishName,boolean seen,BigDecimal duration,long size,String initialStatus){this.id=UUID.randomUUID();this.user=user;this.tank=tank;this.originalFilename=original;this.storedFilename=stored;this.viewType=view;this.fishName=fishName;this.seenBefore=seen;this.durationSeconds=duration;this.fileSizeBytes=size;this.status=initialStatus;this.progress=0;this.attemptCount=0;this.createdAt=Instant.now();this.updatedAt=this.createdAt;}
}
