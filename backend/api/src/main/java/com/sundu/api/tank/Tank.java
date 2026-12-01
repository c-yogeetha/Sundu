package com.sundu.api.tank;
import com.sundu.api.auth.User;
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
@Entity @Table(name="tanks")
public class Tank {
 @Id public UUID id;
 @ManyToOne(fetch=FetchType.LAZY,optional=false) @JoinColumn(name="user_id") public User user;
 @Column(nullable=false,length=100) public String name;
 @Column(name="fish_count",nullable=false) public int fishCount;
 @Column(name="water_volume_litres",precision=8,scale=2) public BigDecimal waterVolumeLitres;
 @Column(name="temperature_c",precision=4,scale=1) public BigDecimal temperatureC;
 @Column(name="created_at",nullable=false) public Instant createdAt;
 protected Tank(){}
 public Tank(User user,String name,int fishCount,BigDecimal volume,BigDecimal temperature){this.id=UUID.randomUUID();this.user=user;this.name=name;this.fishCount=fishCount;this.waterVolumeLitres=volume;this.temperatureC=temperature;this.createdAt=Instant.now();}
}
