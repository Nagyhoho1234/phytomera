#ifndef CROPSIM_CS_LIDAR_H
#define CROPSIM_CS_LIDAR_H
#include "cs_sim.h"
#include "cs_debug.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct cs_scan cs_scan;
/* Scientific organ classes; soil/unknown=0. Id identifies the individual organ. */
#define CS_ORGAN_SOIL 0
#define CS_ORGAN_STEM 1
#define CS_ORGAN_LEAF 2
#define CS_ORGAN_ROOT 3
#define CS_ORGAN_FLOWER 4
#define CS_ORGAN_FRUIT 5
#define CS_ORGAN_TUBER 6
#define CS_ORGAN_KERNEL 7
#define CS_ORGAN_EAR 8
#define CS_ORGAN_STOLON 9
#define CS_ORGAN_SEED 10
#define CS_ORGAN_COTYLEDON 11
#define CS_ORGAN_TASSEL 12
#define CS_ORGAN_COLEOPTILE 13
#define CS_ORGAN_INFLORESCENCE 14
#define CS_ORGAN_MOTHER_TUBER 15
typedef struct cs_scan_point {double x,y,z;float intensity;uint32_t organ_id;uint16_t organ_class,day;} cs_scan_point;
CS_API cs_status CS_CALL cs_scan_create(cs_context* ctx,const char* scanner_yaml_or_json,cs_scan** out);
CS_API void CS_CALL cs_scan_destroy(cs_scan* scan);
/* below mode 0 soil occludes underground; 1 see-through (fiction), 2 excavated unsupported. */
CS_API cs_status CS_CALL cs_scan_run(cs_scan* scan,cs_sim* sim,int32_t day,int32_t below_ground_mode,cs_job** out);
CS_API cs_status CS_CALL cs_scan_points(cs_scan* scan,cs_buffer_view* out);
CS_API cs_status CS_CALL cs_scan_display_points(cs_scan* scan,int32_t frame,int32_t colour_mode,cs_buffer_view* out);
CS_API cs_status CS_CALL cs_scan_stats(cs_scan* scan,char* buf,size_t cap,size_t* needed);
CS_API cs_status CS_CALL cs_export_cloud(cs_scan* scan,const char* path,const char* format);
#ifdef __cplusplus
}
#endif
#endif

