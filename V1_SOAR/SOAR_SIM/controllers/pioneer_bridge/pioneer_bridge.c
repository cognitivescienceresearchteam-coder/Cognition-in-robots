
#include <stdio.h>
#include <stdlib.h>
#include <math.h>

#include <webots/robot.h>
#include <webots/motor.h>
#include <webots/gps.h>
#include <webots/inertial_unit.h>

// ==========================================
// MISSION CONFIGURATION
// ==========================================

#define MISSION_ROOM_COUNT 3

const char mission_order[] = {'A', 'B', 'C'};

// ==========================================
// NAVIGATION CONFIGURATION
// ==========================================

#define PI 3.14159265358979323846

#define MAX_SPEED 5.24
#define DRIVE_SPEED 4.0
#define MAX_TURN_SPEED 2.0

#define WAYPOINT_TOLERANCE 0.20
#define TURN_THRESHOLD 0.6

#define HEADING_KP 2.0
#define HEADING_KD 0.15

#define WALL_MARGIN 0.3

#define DEFAULT_LANES 6
#define MAX_LANES 12
#define MAX_WAYPOINTS 32

#define HALLWAY_CENTER_X 1.5
#define DOOR_APPROACH_DISTANCE 0.5

// ==========================================
// ROOM CONFIGURATION
// ==========================================

typedef struct {

    char name;

    double center_x;
    double center_y;

    double length;
    double width;

    double door_x;
    double door_y;

    int lane_count;

} RoomConfig;


typedef enum {
    QUIET_CLEAN,
    FULL_CLEAN
} CleaningMode;

// Select the cleaning mode here
#define CLEAN_MODE FULL_CLEAN

#define QUIET_CLEAN_SPEED  2.0
#define FULL_CLEAN_SPEED   4.0

// X = short dimension
// Y = long dimension
// Z = vertical

const RoomConfig rooms[] = {

    {
        'A',
        -1.5, -3.0,
        3.0, 3.0,
        0.0, -3.0,
        DEFAULT_LANES
    },

    {
        'B',
        -1.5, 0.0,
        3.0, 3.0,
        0.0, 0.0,
        DEFAULT_LANES
    },

    {
        'C',
        -1.5, 3.0,
        3.0, 3.0,
        0.0, 3.0,
        DEFAULT_LANES
    },

    {
        'D',
        1.5, 0.0,
        9.0, 3.0,
        0.0, 0.0,
        DEFAULT_LANES
    }

};

#define ROOM_COUNT (sizeof(rooms) / sizeof(rooms[0]))

// ==========================================
// STATE MACHINE
// ==========================================

typedef enum {

    ROOM_D,
    ENTER_ROOM,
    CLEAN_ROOM,
    RETURN_TO_D,
    MISSION_COMPLETE

} NavigationState;


// ==========================================
// DATA STRUCTURES
// ==========================================

typedef struct {

    double x;
    double y;

} Waypoint;


typedef struct {

    WbDeviceTag left_motor;
    WbDeviceTag right_motor;

    WbDeviceTag gps;
    WbDeviceTag imu;

    double x;
    double y;
    double z;

    double yaw;

    double previous_heading_error;

    double timestep;

    int heading_initialized;

    int waypoint_index;
    int waypoint_count;

    int running;

    int mission_index;

    int state_initialized;

    NavigationState state;

    Waypoint path[MAX_WAYPOINTS];

    const RoomConfig *current_room;

    int room_cleaned[MISSION_ROOM_COUNT];

} Robot;


// ==========================================
// UTILITY FUNCTIONS
// ==========================================

double clamp(double value, double min, double max) {

    if (value > max)
        return max;

    if (value < min)
        return min;

    return value;
}


double normalize_angle(double angle) {

    while (angle > PI)
        angle -= 2.0 * PI;

    while (angle < -PI)
        angle += 2.0 * PI;

    return angle;
}


// ==========================================
// ROOM LOOKUP
// ==========================================

const RoomConfig *select_room(char room_id) {

    for (int i = 0; i < ROOM_COUNT; i++) {

        if (rooms[i].name == room_id)
            return &rooms[i];

    }

    return NULL;
}


// ==========================================
// STATE NAME
// ==========================================

const char *get_state_name(NavigationState state) {

    switch (state) {

        case ROOM_D:
            return "ROOM D / HALLWAY";

        case ENTER_ROOM:
            return "ENTERING ROOM";

        case CLEAN_ROOM:
            return "CLEANING ROOM";

        case RETURN_TO_D:
            return "RETURNING TO ROOM D";

        case MISSION_COMPLETE:
            return "MISSION COMPLETE";

        default:
            return "UNKNOWN";
    }
}


// ==========================================
// WAYPOINT MANAGEMENT
// ==========================================

void add_waypoint(Robot *robot, double x, double y) {

    if (robot->waypoint_count >= MAX_WAYPOINTS) {

        fprintf(stderr, "ERROR: Waypoint buffer full!\n");

        exit(EXIT_FAILURE);
    }

    robot->path[robot->waypoint_count++] =
        (Waypoint){x, y};
}


void reset_path(Robot *robot) {

    robot->waypoint_count = 0;
    robot->waypoint_index = 0;

    robot->heading_initialized = 0;
}


// ==========================================
// GENERATE ROOM COVERAGE
// ==========================================

void generate_room_coverage(
    Robot *robot,
    const RoomConfig *room
) {

    double x_min =
        room->center_x - room->width / 2.0 + WALL_MARGIN;

    double x_max =
        room->center_x + room->width / 2.0 - WALL_MARGIN;

    double y_min =
        room->center_y - room->length / 2.0 + WALL_MARGIN;

    double y_max =
        room->center_y + room->length / 2.0 - WALL_MARGIN;

    int lanes = room->lane_count;

    if (lanes < 2 || lanes > MAX_LANES) {

        fprintf(stderr, "ERROR: Invalid lane count!\n");

        exit(EXIT_FAILURE);
    }

    double lane_spacing =
        (x_max - x_min) / (lanes - 1);

    printf("\nGenerating Room %c cleaning pattern\n", room->name);

    // Generate serpentine coverage.

    for (int lane = 0; lane < lanes; lane++) {

        double x = x_min + lane * lane_spacing;

        if (lane % 2 == 0) {

            add_waypoint(robot, x, y_min);
            add_waypoint(robot, x, y_max);

        } else {

            add_waypoint(robot, x, y_max);
            add_waypoint(robot, x, y_min);

        }
    }

    printf("Generated %d cleaning waypoints\n",
           robot->waypoint_count);
}


// ==========================================
// STATE MACHINE: ENTER STATE
// ==========================================

void enter_state(Robot *robot) {

    reset_path(robot);

    robot->state_initialized = 1;

    printf("\n====================================\n");
    printf("STATE: %s\n", get_state_name(robot->state));
    printf("====================================\n");

    switch (robot->state) {

        // ----------------------------------
        // ROOM D: SELECT AND APPROACH ROOM
        // ----------------------------------

        case ROOM_D: {

            if (robot->mission_index >= MISSION_ROOM_COUNT) {

                robot->state = MISSION_COMPLETE;

                robot->state_initialized = 0;

                return;
            }

            robot->current_room =
                select_room(mission_order[robot->mission_index]);

            if (robot->current_room == NULL) {

                fprintf(stderr, "ERROR: Invalid room!\n");

                exit(EXIT_FAILURE);
            }

            printf("Next destination: Room %c\n",
                   robot->current_room->name);

            // Navigate along the hallway centerline.

            add_waypoint(
                robot,
                HALLWAY_CENTER_X,
                robot->current_room->door_y
            );

            // Approach the doorway from Room D.

            add_waypoint(
                robot,
                robot->current_room->door_x +
                    DOOR_APPROACH_DISTANCE,
                robot->current_room->door_y
            );

            break;
        }

        // ----------------------------------
        // ENTER ROOM
        // ----------------------------------

        case ENTER_ROOM: {

            printf("Entering Room %c\n",
                   robot->current_room->name);

            // Cross the doorway.

            add_waypoint(
                robot,
                robot->current_room->door_x -
                    DOOR_APPROACH_DISTANCE,
                robot->current_room->door_y
            );

            break;
        }

        // ----------------------------------
        // CLEAN ROOM
        // ----------------------------------

        case CLEAN_ROOM: {

            printf("Cleaning Room %c\n",
                   robot->current_room->name);

            generate_room_coverage(
                robot,
                robot->current_room
            );

            break;
        }

        // ----------------------------------
        // RETURN TO ROOM D
        // ----------------------------------

        case RETURN_TO_D: {

            printf("Returning from Room %c\n",
                   robot->current_room->name);

            // Navigate to the inside of the doorway.

            add_waypoint(
                robot,
                robot->current_room->door_x -
                    DOOR_APPROACH_DISTANCE,
                robot->current_room->door_y
            );

            // Cross back into Room D.

            add_waypoint(
                robot,
                robot->current_room->door_x +
                    DOOR_APPROACH_DISTANCE,
                robot->current_room->door_y
            );

            // Move back to the hallway centerline.

            add_waypoint(
                robot,
                HALLWAY_CENTER_X,
                robot->current_room->door_y
            );

            break;
        }

        // ----------------------------------
        // MISSION COMPLETE
        // ----------------------------------

        case MISSION_COMPLETE: {

            printf("\nALL ROOMS CLEANED!\n");

            printf("Returning to Room D complete.\n");

            robot->running = 0;

            stop_robot(robot);

            break;
        }
    }

    // Print current state waypoints.

    for (int i = 0; i < robot->waypoint_count; i++) {

        printf(
            "Waypoint %02d: X=%.2f Y=%.2f\n",
            i,
            robot->path[i].x,
            robot->path[i].y
        );
    }
}


// ==========================================
// STATE MACHINE: TRANSITIONS
// ==========================================

void transition_state(Robot *robot) {

    printf("\nSTATE FINISHED: %s\n",
           get_state_name(robot->state));

    switch (robot->state) {

        case ROOM_D:

            robot->state = ENTER_ROOM;

            break;

        case ENTER_ROOM:

            robot->state = CLEAN_ROOM;

            break;

        case CLEAN_ROOM:

            printf(
                "\nROOM %c CLEANING COMPLETE!\n",
                robot->current_room->name
            );

            robot->room_cleaned[robot->mission_index] = 1;

            robot->mission_index++;

            robot->state = RETURN_TO_D;

            break;

        case RETURN_TO_D:

            printf(
                "\nSuccessfully returned to Room D "
                "from Room %c\n",
                robot->current_room->name
            );

            // Room D is now the mandatory transition state.

            robot->state = ROOM_D;

            break;

        case MISSION_COMPLETE:

            robot->running = 0;

            break;
    }

    robot->state_initialized = 0;

    robot->heading_initialized = 0;
}


// ==========================================
// INITIALIZE ROBOT
// ==========================================

void initialize_robot(Robot *robot) {

    wb_robot_init();

    robot->timestep =
        wb_robot_get_basic_time_step() / 1000.0;

    robot->left_motor =
        wb_robot_get_device("left wheel");

    robot->right_motor =
        wb_robot_get_device("right wheel");

    robot->gps =
        wb_robot_get_device("gps");

    robot->imu =
        wb_robot_get_device("imu");

    if (robot->left_motor == 0 ||
        robot->right_motor == 0 ||
        robot->gps == 0 ||
        robot->imu == 0) {

        fprintf(stderr, "ERROR: Missing robot device.\n");

        wb_robot_cleanup();

        exit(EXIT_FAILURE);
    }

    wb_gps_enable(
        robot->gps,
        (int)(robot->timestep * 1000)
    );

    wb_inertial_unit_enable(
        robot->imu,
        (int)(robot->timestep * 1000)
    );

    wb_motor_set_position(robot->left_motor, INFINITY);
    wb_motor_set_position(robot->right_motor, INFINITY);

    wb_motor_set_velocity(robot->left_motor, 0);
    wb_motor_set_velocity(robot->right_motor, 0);

    robot->running = 1;

    robot->state = ROOM_D;

    robot->mission_index = 0;

    robot->state_initialized = 0;
}


// ==========================================
// READ POSITION
// ==========================================

void read_position(Robot *robot) {

    const double *gps =
        wb_gps_get_values(robot->gps);

    const double *imu =
        wb_inertial_unit_get_roll_pitch_yaw(robot->imu);

    robot->x = gps[0];
    robot->y = gps[1];
    robot->z = gps[2];

    robot->yaw = imu[2];
}


// ==========================================
// MOTOR CONTROL
// ==========================================

void set_motor_speeds(
    Robot *robot,
    double left,
    double right
) {

    left = clamp(left, -MAX_SPEED, MAX_SPEED);
    right = clamp(right, -MAX_SPEED, MAX_SPEED);

    wb_motor_set_velocity(robot->left_motor, left);
    wb_motor_set_velocity(robot->right_motor, right);
}


void stop_robot(Robot *robot) {

    set_motor_speeds(robot, 0, 0);
}


// ==========================================
// HEADING PD CONTROLLER
// ==========================================

double heading_controller(Robot *robot, double error) {

    double derivative = 0.0;

    if (robot->heading_initialized &&
        robot->timestep > 0.0) {

        derivative =
            normalize_angle(
                error - robot->previous_heading_error
            ) / robot->timestep;
    }

    robot->previous_heading_error = error;

    robot->heading_initialized = 1;

    double correction =
        HEADING_KP * error +
        HEADING_KD * derivative;

    return clamp(
        correction,
        -MAX_TURN_SPEED,
        MAX_TURN_SPEED
    );
}


// ==========================================
// NAVIGATE CURRENT WAYPOINT
// ==========================================

void navigate_to_waypoint(Robot *robot) {

    if (robot->waypoint_index >= robot->waypoint_count) {

        stop_robot(robot);

        return;
    }

    Waypoint target =
        robot->path[robot->waypoint_index];

    double dx = target.x - robot->x;
    double dy = target.y - robot->y;

    double distance =
        sqrt(dx * dx + dy * dy);

    // --------------------------------------
    // WAYPOINT ARRIVAL
    // --------------------------------------

    if (distance < WAYPOINT_TOLERANCE) {

        stop_robot(robot);

        printf(
            "Reached waypoint %d/%d: X=%.2f Y=%.2f\n",
            robot->waypoint_index + 1,
            robot->waypoint_count,
            robot->x,
            robot->y
        );

        robot->waypoint_index++;

        robot->heading_initialized = 0;

        return;
    }

    // --------------------------------------
    // DESIRED HEADING
    // --------------------------------------

    double desired_yaw = atan2(dy, dx);

    double heading_error =
        normalize_angle(desired_yaw - robot->yaw);

    // --------------------------------------
    // HEADING CONTROL
    // --------------------------------------

    double correction =
        heading_controller(robot, heading_error);

    // Turn in place when necessary.

    if (fabs(heading_error) > TURN_THRESHOLD) {

        set_motor_speeds(
            robot,
            -correction,
            correction
        );

        return;
    }

    // --------------------------------------
    // SPEED CONTROL
    // --------------------------------------

    double forward_speed =
        fmin(DRIVE_SPEED, 1.5 * distance);

    double heading_factor =
        clamp(cos(heading_error), 0.0, 1.0);

    forward_speed *= heading_factor;

    double left =
        forward_speed - correction;

    double right =
        forward_speed + correction;

    set_motor_speeds(robot, left, right);
}


// ==========================================
// MAIN CONTROL LOOP
// ==========================================

int main(void) {

    Robot robot = {0};

    initialize_robot(&robot);

    if (wb_robot_step(
        (int)(robot.timestep * 1000)
    ) == -1) {

        wb_robot_cleanup();

        return EXIT_SUCCESS;
    }

    read_position(&robot);

    printf(
        "\n====================================\n"
        "CLEANING ROBOT INITIALIZED\n"
        "Starting in Room D\n"
        "Initial position: X=%.2f Y=%.2f Z=%.2f\n"
        "Initial yaw: %.3f\n"
        "====================================\n",
        robot.x,
        robot.y,
        robot.z,
        robot.yaw
    );

    // --------------------------------------
    // STATE MACHINE LOOP
    // --------------------------------------

    int counter = 0;

    while (
        robot.running &&
        wb_robot_step(
            (int)(robot.timestep * 1000)
        ) != -1
    ) {

        read_position(&robot);

        // Initialize the current state's path.

        if (!robot.state_initialized) {

            enter_state(&robot);
        }

        if (!robot.running)
            break;

        // Execute current state navigation.

        navigate_to_waypoint(&robot);

        // Check whether current state is complete.

        if (robot.waypoint_index >= robot.waypoint_count) {

            transition_state(&robot);
        }

        // ----------------------------------
        // STATUS OUTPUT
        // ----------------------------------

        if (++counter >= 20) {

            counter = 0;

            printf(
                "[%s] ",
                get_state_name(robot.state)
            );

            if (robot.current_room != NULL) {

                printf(
                    "Room %c | ",
                    robot.current_room->name
                );
            }

            printf(
                "Position X=%.2f Y=%.2f | "
                "Yaw=%.2f | "
                "Waypoint %d/%d\n",

                robot.x,
                robot.y,
                robot.yaw,

                robot.waypoint_index,
                robot.waypoint_count
            );
        }
    }

    stop_robot(&robot);

    wb_robot_cleanup();

    return EXIT_SUCCESS;
}
