#ifndef CROPSIM_CS_SIM_H
#define CROPSIM_CS_SIM_H
#include "cs_context.h"
#include "cs_job.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct cs_sim cs_sim;
CS_API cs_status CS_CALL cs_sim_create(cs_context* ctx, const char* run_spec_json, cs_sim** out);
CS_API void CS_CALL cs_sim_destroy(cs_sim* sim);
CS_API cs_status CS_CALL cs_sim_run_to(cs_sim* sim, int32_t day);
CS_API cs_status CS_CALL cs_sim_run_to_async(cs_sim* sim,int32_t day,cs_job** out);
CS_API cs_status CS_CALL cs_sim_current_day(cs_sim* sim, int32_t* day);
CS_API cs_status CS_CALL cs_sim_last_day(cs_sim* sim, int32_t* day);
CS_API cs_status CS_CALL cs_sim_state_hash(cs_sim* sim, int32_t day, uint8_t out[16]);
/* Snapshot contains lifecycle, metrics, events, organs and provenance. UTF-8 JSON, needed includes NUL. */
CS_API cs_status CS_CALL cs_sim_snapshot_json(cs_sim* sim, int32_t day, char* buf, size_t cap, size_t* needed);
CS_API cs_status CS_CALL cs_sim_get_diagnostics(cs_sim* sim, char* buf, size_t cap, size_t* needed);
#ifdef __cplusplus
}
#endif
#endif

