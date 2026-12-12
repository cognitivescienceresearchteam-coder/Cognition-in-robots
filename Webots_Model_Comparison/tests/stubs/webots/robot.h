#ifndef TEST_WEBOTS_ROBOT_H
#define TEST_WEBOTS_ROBOT_H
typedef int WbDeviceTag;
void wb_robot_init(void);
void wb_robot_cleanup(void);
int wb_robot_step(int);
double wb_robot_get_basic_time_step(void);
double wb_robot_get_time(void);
WbDeviceTag wb_robot_get_device(const char *);
#endif
