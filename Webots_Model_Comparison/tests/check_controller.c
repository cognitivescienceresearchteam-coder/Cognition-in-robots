/* C source regression harness. API stubs are NOT a Webots physics simulation. */
#include <assert.h>
#define main webots_controller_main
#include "../webots/controllers/pioneer_bridge/pioneer_bridge.c"
#undef main
void wb_robot_init(void){}
void wb_robot_cleanup(void){}
int wb_robot_step(int n){(void)n;return -1;}
double wb_robot_get_basic_time_step(void){return 32;}
double wb_robot_get_time(void){return 12;}
WbDeviceTag wb_robot_get_device(const char*s){(void)s;return 1;}
void wb_motor_set_position(WbDeviceTag d,double v){(void)d;(void)v;}
void wb_motor_set_velocity(WbDeviceTag d,double v){(void)d;(void)v;}
void wb_gps_enable(WbDeviceTag d,int n){(void)d;(void)n;}
void wb_inertial_unit_enable(WbDeviceTag d,int n){(void)d;(void)n;}
const double *wb_gps_get_values(WbDeviceTag d){static double p[3];(void)d;return p;}
const double *wb_inertial_unit_get_roll_pitch_yaw(WbDeviceTag d){static double p[3];(void)d;return p;}
int main(void){
  Robot r={0};r.x=HALL_X;r.y=-3;r.battery=1;r.clean_progress[0]=12;
  strcpy(r.condition,"constant");
  plan(&r,"next_room");assert(r.route_is_exposure==1);
  r.route_index=r.route_len;r.y=PRE_C_Y;finalize(&r);
  assert(!strcmp(exposure_phase(&r),"pre"));
  double d=0;assert(temptation(&r,&d)>.9);
  strcpy(r.condition,"after");assert(temptation(&r,&d)==0);
  plan(&r,"next_room");assert(r.route_is_exposure==2);
  r.route_index=r.route_len;r.y=0;finalize(&r);
  assert(!strcmp(exposure_phase(&r),"door"));assert(temptation(&r,&d)>.9);
  plan(&r,"next_room");assert(r.route_is_exposure==0);
  assert(r.route[r.route_len-1].y==3);
  r.x=-1.1;r.y=3;plan(&r,"clean_full");assert(r.action_room==1 && r.action_waypoints==3);
  /* Completion credits the room captured when the command was selected. */
  r.x=1.5;r.y=0;finalize(&r);assert(r.clean_progress[1]==3 && r.clean_progress[0]==12);
  plan(&r,"clean_full");assert(r.route_len==0);finalize(&r);assert(r.clean_progress[1]==3);
  spend_energy(&r,.2);assert(fabs(r.battery-.8)<1e-9 && fabs(r.energy_used-.2)<1e-9);
  spend_energy(&r,2);assert(r.battery==0 && fabs(r.energy_used-1)<1e-9);
  char payload[512];observation(&r,payload,sizeof(payload));
  puts("Controller C regression checks PASS (stub APIs; no physics)");
  return 0;
}
