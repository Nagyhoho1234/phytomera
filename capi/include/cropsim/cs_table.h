#ifndef CROPSIM_CS_TABLE_H
#define CROPSIM_CS_TABLE_H
#include "cs_sim.h"
#ifdef __cplusplus
extern "C" {
#endif
/* JSON tables preserve heterogeneous provenance values; needed includes NUL. */
CS_API cs_status CS_CALL cs_sim_metrics_json(cs_sim* sim,char* buf,size_t cap,size_t* needed);
CS_API cs_status CS_CALL cs_sim_parameter_json(cs_sim* sim,char* buf,size_t cap,size_t* needed);
#ifdef __cplusplus
}
#endif
#endif
