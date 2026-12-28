#ifndef XH1_POLICY_H
#define XH1_POLICY_H
#include <stdint.h>
#include <stdbool.h>
/* Pure decision model. No addresses, I/O, actuator units or camera entry point.
   All coordinates span 0..1000. IDs are persistent nonzero track IDs, not slots.
   Zero-initialize State and reset on discontinuity, scene/mode/config change. */
enum { MAX_FACES = 8 };
typedef struct { uint16_t id, x, y, confidence; } Face;
typedef struct {
    bool enabled, face_only, box_priority, recovery, gate;
    uint16_t grace_ms, min_confidence, deadband;
} Config;
typedef struct {
    uint32_t ms;
    bool movie_afc, data_valid, override, resume, reading_ok;
    uint16_t box_x, box_y, radius;
    uint8_t count;
    Face faces[MAX_FACES];
    /* Abstract signed error for the selected face, never a motor command. */
    uint16_t measured_id;
    int16_t error;
} Frame;
typedef struct {
    bool manual, lost, had_frame, recheck;
    uint16_t target;
    uint32_t lost_at, last_ms;
} State;
typedef enum { STOCK, HOLD, FOLLOW, USER_CONTROL, REACQUIRE } Action;
typedef struct { Action action; uint16_t id; } Decision;
Decision decide(State *s, const Config *c, const Frame *f);
#endif
