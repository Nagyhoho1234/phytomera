#ifndef CROPSIM_CS_JOB_H
#define CROPSIM_CS_JOB_H
#include "cs_base.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct cs_job cs_job;
CS_API cs_status CS_CALL cs_job_progress(cs_job* job,float* progress);
/* Returns BUSY until finished, then actual operation status; timeout is milliseconds. */
CS_API cs_status CS_CALL cs_job_wait(cs_job* job,uint32_t timeout_ms);
CS_API cs_status CS_CALL cs_job_status(cs_job* job,cs_status* status);
CS_API void CS_CALL cs_job_cancel(cs_job* job);
CS_API void CS_CALL cs_job_destroy(cs_job* job);
#ifdef __cplusplus
}
#endif
#endif
