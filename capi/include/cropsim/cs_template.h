#ifndef CROPSIM_CS_TEMPLATE_H
#define CROPSIM_CS_TEMPLATE_H
#include "cs_context.h"
#ifdef __cplusplus
extern "C" {
#endif
CS_API cs_status CS_CALL cs_template_validate(cs_context* ctx,const char* path_or_json,char* buf,size_t cap,size_t* needed);
CS_API cs_status CS_CALL cs_template_options(cs_context* ctx,const char* path,const char* paramset,char* buf,size_t cap,size_t* needed);
CS_API cs_status CS_CALL cs_template_hash(cs_context* ctx,const char* path,const char* run_spec_json,uint8_t out[16]);
#ifdef __cplusplus
}
#endif
#endif
