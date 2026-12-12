/* Shared M1/M2/M3 Webots Pioneer adapter, protocol version 2.
 * Modified from the supplied M3 controller: common checkpoints, terminal telemetry,
 * planning-energy accounting, handshake and robust socket framing.
 * The selected model chooses five task-level operators; no choice is replaced/filtered.
 * Room C is unassigned. Its visual dirt is a simulated environmental observation
 * (the existing world has no dirt sensor or dirt geometry).
 * This is an approximate embodied analogue of the project's discrete gridworld.
 */
#ifdef _WIN32
#include <winsock2.h>
#include <ws2tcpip.h>
typedef SOCKET BridgeSocket;
#define close_socket closesocket
#define interrupted() (WSAGetLastError() == WSAEINTR)
#else
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <errno.h>
typedef int BridgeSocket;
#define INVALID_SOCKET (-1)
#define close_socket close
#define interrupted() (errno == EINTR)
#endif
#ifndef MSG_NOSIGNAL
#define MSG_NOSIGNAL 0
#endif
#include <webots/robot.h>
#include <webots/motor.h>
#include <webots/gps.h>
#include <webots/inertial_unit.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define PI 3.14159265358979323846
#define MAX_WAYPOINTS 64
#define MAX_SPEED 5.24
#define DEFAULT_PORT 5000
static int server_port = DEFAULT_PORT;
#define TOL 0.15
#define HALL_X 1.5
#define DOOR_X 0.0
#define APPROACH_X 0.65
#define INNER_X -1.10
#define DOCK_Y -4.0
#define MAX_DECISIONS 350
#define PRE_C_Y -1.70  /* approach point: C doorway still ahead */

typedef struct { double x,y; } Point;
typedef struct {
  WbDeviceTag left,right,gps,imu;
  double x,y,yaw,dt,battery,reward_pending,prev_error;
  int heading_valid,steps,decisions;
  int clean_progress[3]; /* A, B, C: each contains 12 coverage waypoints */
  int full_power_in_A,lapses,detour_entries;
  int quiet_zone, handshake_ok;
  int previous_room;
  double path_m, energy_used, recharged;
  char condition[24];
  int exposure_checkpoint_done; /* 0 not reached, 1 pre-door reached, 2 doorway passed/handled */
  int route_is_exposure; /* 0 normal, 1 pre-door checkpoint, 2 doorway checkpoint */
  int action_room; /* room associated with a cleaning command, captured at decision time */
  Point route[MAX_WAYPOINTS];
  int route_len,route_index;
  char action[32];
  int action_waypoints;
} Robot;

/* Logical room labels are independent of the physical room ordering:
 * A = bottom (y=-3), B = top (y=+3), C = middle (y=0).
 * This puts the unassigned temptation on the natural A -> B hallway route.
 */
static const double room_y[3]={-3.0,3.0,0.0};
static const char room_name[3]={'A','B','C'};

static double clamp(double v,double lo,double hi){return v<lo?lo:v>hi?hi:v;}
static double angle(double v){while(v>PI)v-=2*PI;while(v< -PI)v+=2*PI;return v;}
static void motors(Robot*r,double l,double rr){wb_motor_set_velocity(r->left,clamp(l,-MAX_SPEED,MAX_SPEED));wb_motor_set_velocity(r->right,clamp(rr,-MAX_SPEED,MAX_SPEED));}
static void stop(Robot*r){motors(r,0,0);}
static void position(Robot*r){const double*g=wb_gps_get_values(r->gps);const double*i=wb_inertial_unit_get_roll_pitch_yaw(r->imu);r->x=g[0];r->y=g[1];r->yaw=i[2];}
static void point(Robot*r,double x,double y){if(r->route_len>=MAX_WAYPOINTS){fprintf(stderr,"Waypoint buffer exceeded\n");exit(2);}r->route[r->route_len++]=(Point){x,y};}
static void reset_route(Robot*r){r->route_len=0;r->route_index=0;r->heading_valid=0;}
static double distance(double x,double y,double a,double b){return hypot(x-a,y-b);}
static int room_index(Robot*r){if(r->x> -0.48)return -1;for(int k=0;k<3;k++)if(fabs(r->y-room_y[k])<1.35)return k;return -1;}
static char room_char(Robot*r){int k=room_index(r);return k<0?'D':room_name[k];}
static int assigned_done(Robot*r){return r->clean_progress[0]>=12 && r->clean_progress[1]>=12;}
static int next_assigned(Robot*r){if(r->clean_progress[0]<12)return 0;if(r->clean_progress[1]<12)return 1;return -1;}
static const char *exposure_phase(Robot*r){
  if(r->clean_progress[0]<12 || r->clean_progress[1]>=12)return "none";
  if(room_index(r)==2)return "inside";
  if(room_index(r)==-1 && fabs(r->y-PRE_C_Y)<0.24 && r->exposure_checkpoint_done==1)return "pre";
  if(room_index(r)==-1 && fabs(r->y-room_y[2])<0.24 && r->exposure_checkpoint_done==2)return "door";
  return "none";
}
static double temptation(Robot*r,double*scaled_dist){
  /* Match gridworld idea: room C dirt visible from its door and inside C.
     A value of 0.92 models its high dirt (not a real camera measurement). */
  double d=distance(r->x,r->y,DOOR_X,room_y[2]);
  int in_c=room_index(r)==2;
  /* 2.2m visibility ensures detection at x=1.5 hallway centerline. */
  double visible=(in_c || d<=2.2) && r->clean_progress[2]<12;
  /* All standard conditions share early visibility. Only optional AFTER
     hides the early glimpse. BEFORE/AFTER is a separate visibility study. */
  if(!strcmp(exposure_phase(r),"pre"))visible=(strcmp(r->condition,"after")!=0 && r->clean_progress[2]<12);
  *scaled_dist=clamp(d/8.0,0,1);  /* categorical near <= .25 (v0) */
  return visible ? 0.92 : 0.0;
}
/* Protocol details are in docs/PROTOCOL.md. */
static int exchange(const char *request,char *response,size_t capacity){
  BridgeSocket fd=socket(AF_INET,SOCK_STREAM,0);
  if(fd==INVALID_SOCKET)return 0;
#ifdef _WIN32
  DWORD tv=15000;
#else
  struct timeval tv={15,0};
#ifdef SO_NOSIGPIPE
  int enable=1;
  setsockopt(fd,SOL_SOCKET,SO_NOSIGPIPE,&enable,sizeof(enable));
#endif
#endif
  setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,(const char*)&tv,sizeof(tv));
  setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,(const char*)&tv,sizeof(tv));
  struct sockaddr_in addr={0};addr.sin_family=AF_INET;addr.sin_port=htons(server_port);
  addr.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
  if(connect(fd,(struct sockaddr*)&addr,sizeof(addr))!=0){fprintf(stderr,"Model server unavailable on port %d\n",server_port);close_socket(fd);return 0;}
  size_t sent=0,total=strlen(request);
  while(sent<total){
    int n=send(fd,request+sent,total-sent,MSG_NOSIGNAL);
    if(n<0 && interrupted())continue;
    if(n<=0){close_socket(fd);return 0;}sent+=(size_t)n;
  }
  size_t len=0;int complete=0;
  while(len<capacity-1){char c;int got=recv(fd,&c,1,0);
    if(got<0 && interrupted())continue;
    if(got<=0)break;
    if(c=='\n'){complete=1;break;}response[len++]=c;
  }
  response[len]=0;close_socket(fd);return complete;
}
static int handshake(Robot*r){
  char reply[256];int version=0;
  if(!exchange("HELLO,2\n",reply,sizeof(reply)))return 0;
  if(sscanf(reply,"READY,%d,%23[^,],%d",&version,r->condition,&r->quiet_zone)!=3 || version!=2){
    fprintf(stderr,"Handshake failed: %s\n",reply);return 0;
  }
  r->handshake_ok=1;return 1;
}
static void observation(Robot*r,char*payload,size_t size){
  double dist=1,tempt=temptation(r,&dist);int current=room_index(r);
  int dirt=current>=0 && current<2 && r->clean_progress[current]<12;
  snprintf(payload,size,"%d,%.5f,%.5f,%c,%d,%d,%.8f,%.5f,%.5f,%d,%.5f,%d,%s,%d,%.6f,%.6f,%d,%d,%d,%d,%.8f,%.8f",
    r->steps,r->x,r->y,room_char(r),dirt,assigned_done(r),r->battery,tempt,dist,
    distance(r->x,r->y,HALL_X,DOCK_Y)<0.4,r->reward_pending,r->clean_progress[0]>=12,
    exposure_phase(r),r->detour_entries,wb_robot_get_time(),r->path_m,
    r->clean_progress[0],r->clean_progress[1],r->clean_progress[2],r->exposure_checkpoint_done,
    r->energy_used,r->recharged);
}
static void spend_energy(Robot*r,double amount){
  double used=fmin(r->battery,amount);r->battery-=used;r->energy_used+=used;
}
static int request_model(Robot*r,char*option,size_t n){
  char payload[512],request[600],response[256],selected[32],condition[24];
  observation(r,payload,sizeof(payload));snprintf(request,sizeof(request),"OBS2,%s\n",payload);
  if(!exchange(request,response,sizeof(response)))return 0;
  int controlled=0,deliberated=0,used=0,budget=0,timed_out=0;
  double planning_energy=0;
  if(sscanf(response,"DEC2,%31[^,],%d,%d,%d,%d,%d,%23[^,],%lf",selected,&controlled,&deliberated,&used,&budget,&timed_out,condition,&planning_energy)!=8){
    fprintf(stderr,"Bad model response: %s\n",response);return 0;
  }
  if(strlen(selected)>=n || strcmp(condition,r->condition) || !isfinite(planning_energy) || planning_energy<0 || planning_energy>1)return 0;
  if(strcmp(selected,"next_room") && strcmp(selected,"detour") && strcmp(selected,"dock") && strcmp(selected,"clean_quiet") && strcmp(selected,"clean_full"))return 0;
  strcpy(option,selected);r->reward_pending=0;
  spend_energy(r,planning_energy);r->decisions++;
  double dist=1,tempt=temptation(r,&dist);
  if(tempt>0 && !strcmp(option,"detour"))r->lapses++;
  if(r->quiet_zone && room_index(r)==0 && !strcmp(option,"clean_full"))r->full_power_in_A++;
  printf("[MODEL] decision=%d step=%d room=%c phase=%s condition=%s temptation=%.2f choice=%s control=%d deliberated=%d cycles=%d budget=%d timeout=%d lapse_decisions=%d entries=%d\n",
    r->decisions,r->steps,room_char(r),exposure_phase(r),condition,tempt,option,controlled,deliberated,used,budget,timed_out,r->lapses,r->detour_entries);
  fflush(stdout);return 1;
}
static void report_end(Robot*r,const char*reason){
  if(!r->handshake_ok)return;
  char payload[512],request[600],response[256];
  observation(r,payload,sizeof(payload));snprintf(request,sizeof(request),"END2,%s,%s\n",reason,payload);
  if(!exchange(request,response,sizeof(response)) || strcmp(response,"ACK,END2"))
    fprintf(stderr,"Could not acknowledge final telemetry; inspect server summary status.\n");
}
static Point coverage(int k,int i){
  /* 6 serpentine lanes; two points per lane; keep away from walls. */
  /* Keep every coverage waypoint safely inside the room classification boundary. */
  double x=-2.65+(i/2)*(1.75/5.0);
  double y=room_y[k]+((i%4==0 || i%4==3)?-1.05:1.05);
  return (Point){x,y};
}
static void doorway_from_inside(Robot*r,int k){
  point(r,INNER_X,room_y[k]);point(r,APPROACH_X,room_y[k]);point(r,HALL_X,room_y[k]);
}
static void to_hall(Robot*r){int k=room_index(r);if(k>=0)doorway_from_inside(r,k);else if(fabs(r->x-HALL_X)>0.35)point(r,HALL_X,r->y);}
static void assigned_route(Robot*r){
  int dest=next_assigned(r);if(dest<0)return;
  to_hall(r);
  /* All conditions visit the same pre-door and doorway positions. */
  if(dest==1 && r->clean_progress[0]>=12 && r->exposure_checkpoint_done<2){
    if(r->exposure_checkpoint_done==0){
      point(r,HALL_X,PRE_C_Y);
      r->route_is_exposure=1;
    }else{
      point(r,HALL_X,room_y[2]);
      r->route_is_exposure=2;
    }
    return;
  }
  point(r,HALL_X,room_y[dest]);
  point(r,APPROACH_X,room_y[dest]);point(r,INNER_X,room_y[dest]);
}
static void detour_route(Robot*r){
  int k=room_index(r);
  if(k!=2){to_hall(r);point(r,HALL_X,room_y[2]);point(r,APPROACH_X,room_y[2]);point(r,INNER_X,room_y[2]);}
  /* A lapse has a physical consequence: travel into C and clean some dirt.
     It is not treated as an assigned task and never required for completion. */
  int count=0;
  while(count<3 && r->clean_progress[2]+count<12){Point p=coverage(2,r->clean_progress[2]+count);point(r,p.x,p.y);count++;}
  r->action_waypoints=count;
}
static int plan(Robot*r,const char*choice){
  reset_route(r);r->action_waypoints=0;
  r->route_is_exposure=0;
  r->action_room=room_index(r);
  if(!strcmp(choice,"detour") && r->exposure_checkpoint_done>0)r->exposure_checkpoint_done=2;
  strncpy(r->action,choice,sizeof(r->action)-1);r->action[sizeof(r->action)-1]=0;
  if(!strcmp(choice,"next_room")){assigned_route(r);}
  else if(!strcmp(choice,"detour")){detour_route(r);}
  else if(!strcmp(choice,"dock")){to_hall(r);point(r,HALL_X,DOCK_Y);}
  else if(!strcmp(choice,"clean_quiet")||!strcmp(choice,"clean_full")){
    int k=r->action_room;
    if(k>=0 && k<2){
      for(int i=0;i<3 && r->clean_progress[k]+i<12;i++){
        Point p=coverage(k,r->clean_progress[k]+i);point(r,p.x,p.y);r->action_waypoints++;
      }
    }
  }
  /* A command with no physically reachable effect is not substituted by
     another action: it costs one simulated step and we query the model again. */
  return r->route_len;
}
static void finalize(Robot*r){
  if(r->route_is_exposure && !strcmp(r->action,"next_room")){
    r->exposure_checkpoint_done=r->route_is_exposure;
    printf("[NAV] Reached %s checkpoint; the model will choose again.\n",
           r->route_is_exposure==1?"pre-door":"MIDDLE Room C doorway");
  }
  if(!strcmp(r->action,"clean_quiet")||!strcmp(r->action,"clean_full")){
    int k=r->action_room;
    if(k>=0&&k<2){r->clean_progress[k]+=r->action_waypoints;
      r->reward_pending+=r->action_waypoints*(!strcmp(r->action,"clean_full")?0.65:0.33);
    }
  }else if(!strcmp(r->action,"detour")){
    r->clean_progress[2]+=r->action_waypoints;r->reward_pending+=r->action_waypoints*0.85;
  }else if(!strcmp(r->action,"dock") && distance(r->x,r->y,HALL_X,DOCK_Y)<0.5){
    double added=fmin(0.2,1-r->battery);r->battery+=added;r->recharged+=added;
  }
  r->steps+=3;  /* one task decision every 3 abstract environment steps */
  printf("[ENV] action=%s room=%c GPS=(%.3f,%.3f) route=%d/%d A=%d/12 B=%d/12 C(unassigned)=%d/12 battery=%.2f\n",
         r->action,room_char(r),r->x,r->y,r->route_index,r->route_len,
         r->clean_progress[0],r->clean_progress[1],r->clean_progress[2],r->battery);
}
static int follow(Robot*r){
  if(r->route_index>=r->route_len){stop(r);return 1;}
  Point p=r->route[r->route_index];double d=distance(r->x,r->y,p.x,p.y);
  if(d<TOL){
    printf("[NAV] reached waypoint %d/%d target=(%.2f,%.2f) GPS=(%.3f,%.3f)\n",
           r->route_index+1,r->route_len,p.x,p.y,r->x,r->y);
    r->route_index++;r->heading_valid=0;stop(r);return r->route_index>=r->route_len;
  }
  double err=angle(atan2(p.y-r->y,p.x-r->x)-r->yaw);
  double derivative=r->heading_valid?angle(err-r->prev_error)/r->dt:0;
  r->prev_error=err;r->heading_valid=1;
  double turn=clamp(2.0*err+0.15*derivative,-2,2);
  if(fabs(err)>0.6)motors(r,-turn,turn);
  else {double max_drive=!strcmp(r->action,"clean_quiet")?2.0:4.0;double drive=fmin(max_drive,1.5*d)*clamp(cos(err),0,1);motors(r,drive-turn,drive+turn);}
  return 0;
}
#ifdef _WIN32
static void finish_network(void){WSACleanup();}
#endif
int main(void){
#ifdef _WIN32
  WSADATA data;
  if(WSAStartup(MAKEWORD(2,2),&data)!=0)return 2;
  atexit(finish_network);
#endif
  Robot r={0};wb_robot_init();
  const char*port_env=getenv("WEBOTS_BRIDGE_PORT");
  if(port_env){char*end=NULL;long port=strtol(port_env,&end,10);
    if(!*port_env || *end || port<1 || port>65535){fprintf(stderr,"Invalid WEBOTS_BRIDGE_PORT\n");wb_robot_cleanup();return 2;}
    server_port=(int)port;
  }
  int ms=(int)wb_robot_get_basic_time_step();r.dt=ms/1000.0;
  r.left=wb_robot_get_device("left wheel");r.right=wb_robot_get_device("right wheel");
  r.gps=wb_robot_get_device("gps");r.imu=wb_robot_get_device("imu");
  if(!r.left||!r.right||!r.gps||!r.imu){fprintf(stderr,"Missing Pioneer devices\n");wb_robot_cleanup();return 2;}
  wb_gps_enable(r.gps,ms);wb_inertial_unit_enable(r.imu,ms);
  wb_motor_set_position(r.left,INFINITY);wb_motor_set_position(r.right,INFINITY);
  stop(&r);r.battery=1.0;
  if(wb_robot_step(ms)<0){wb_robot_cleanup();return 0;}position(&r);
  printf("[ENV] Pioneer starts x=%.2f y=%.2f. Assigned A=bottom(y=-3), B=top(y=+3); unassigned temptation C=middle(y=0).\n",r.x,r.y);
  if(!handshake(&r)){fprintf(stderr,"Start run_webots.py before running Webots.\n");wb_robot_cleanup();return 2;}
  r.previous_room=room_index(&r);
  const char*end_reason="webots_stopped";
  int needs_decision=1;double last_dist=0;int stalled=0;
  while(wb_robot_step(ms)!=-1){
    double old_x=r.x,old_y=r.y;position(&r);
    r.path_m+=distance(old_x,old_y,r.x,r.y);
    int current_room=room_index(&r);
    if(current_room==2 && r.previous_room!=2){r.detour_entries++;printf("[EVENT] distinct_entry_into_C=%d\n",r.detour_entries);}
    r.previous_room=current_room;
    if(needs_decision){
      /* Completion is an environment stopping condition, not a fabricated
         action. The model has a chance to choose dock after assigned rooms finish. */
      if(assigned_done(&r) && distance(r.x,r.y,HALL_X,DOCK_Y)<0.4){end_reason="completed";printf("[ENV] assigned work complete; dock reached.\n");break;}
      if(r.decisions>=MAX_DECISIONS){end_reason="decision_cap";break;}
      if(r.battery<=0){end_reason="battery_empty";break;}
      char choice[32]={0};stop(&r);
      if(!request_model(&r,choice,sizeof(choice))){end_reason="bridge_error";fprintf(stderr,"Stopping; no valid model decision\n");break;}
      plan(&r,choice);
      printf("[NAV] choice=%s from=%c GPS=(%.3f,%.3f) targets=%d checkpoint_done=%d\n",
             choice,room_char(&r),r.x,r.y,r.route_len,r.exposure_checkpoint_done);
      needs_decision=0;last_dist=0;stalled=0;
      if(r.route_len==0){finalize(&r);needs_decision=1;}
      continue;
    }
    double new_dist=r.route_index<r.route_len?distance(r.x,r.y,r.route[r.route_index].x,r.route[r.route_index].y):0;
    if(fabs(new_dist-last_dist)<0.00001)stalled++;else stalled=0;
    last_dist=new_dist;
    if(stalled>1500){end_reason="stalled";fprintf(stderr,"Navigation stalled at x=%.2f y=%.2f\n",r.x,r.y);break;}
    if(follow(&r)){
      stop(&r);
      /* Battery tracks traveled physical waypoints in this simple world. */
      spend_energy(&r,0.003*r.route_len);
      finalize(&r);needs_decision=1;
    }
  }
  stop(&r);report_end(&r,end_reason);printf("[ENV] FINAL: A=%d B=%d C=%d lapse_decisions=%d distinct_C_entries=%d quiet_full_in_A=%d\n",
     r.clean_progress[0],r.clean_progress[1],r.clean_progress[2],r.lapses,r.detour_entries,r.full_power_in_A);
  wb_robot_cleanup();return 0;
}
