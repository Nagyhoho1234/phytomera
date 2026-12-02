#ifndef CROPSIM_CS_EXPORT_H
#define CROPSIM_CS_EXPORT_H
#include "cs_mesh.h"
#ifdef __cplusplus
extern "C" {
#endif
CS_API cs_status CS_CALL cs_export_mesh(cs_sim* sim,const cs_mesh_request* req,const char* path,const char* format);
CS_API cs_status CS_CALL cs_export_rsml(cs_sim* sim,int32_t day,const char* path);
CS_API cs_status CS_CALL cs_export_organs(cs_sim* sim,int32_t day,const char* path,const char* format);
CS_API cs_status CS_CALL cs_bundle_save(cs_sim* sim,const char* path,const char* view_json);
CS_API cs_status CS_CALL cs_bundle_load(cs_context* ctx,const char* path,cs_sim** out);
#ifdef __cplusplus
}
#endif
#endif

