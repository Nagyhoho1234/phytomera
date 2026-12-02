#ifndef CROPSIM_CS_TABLE_H
#define CROPSIM_CS_TABLE_H
#include "cs_sim.h"
#ifdef __cplusplus
extern "C" {
#endif
#define CS_COLUMN_F64 1
#define CS_COLUMN_UTF8 2
typedef struct cs_column {const char* name;const char* unit;uint32_t type,stride;const void* data;} cs_column;
typedef struct cs_table_view {uint32_t struct_size;uint64_t row_count;uint32_t column_count;const cs_column* columns;uint64_t lease;} cs_table_view;
CS_API cs_status CS_CALL cs_sim_organ_table(cs_sim* sim,int32_t day,cs_table_view* out);
CS_API cs_status CS_CALL cs_sim_metrics_table(cs_sim* sim,cs_table_view* out);
CS_API cs_status CS_CALL cs_sim_stage_table(cs_sim* sim,cs_table_view* out);
CS_API cs_status CS_CALL cs_sim_parameter_table(cs_sim* sim,cs_table_view* out);
/* JSON tables preserve heterogeneous provenance values; needed includes NUL. */
CS_API cs_status CS_CALL cs_sim_metrics_json(cs_sim* sim,char* buf,size_t cap,size_t* needed);
CS_API cs_status CS_CALL cs_sim_parameter_json(cs_sim* sim,char* buf,size_t cap,size_t* needed);
#ifdef __cplusplus
}
#endif
#endif

