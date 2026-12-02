#ifndef CROPSIM_CS_MESH_H
#define CROPSIM_CS_MESH_H
#include "cs_sim.h"
#ifdef __cplusplus
extern "C" {
#endif
/* Vertices interleaved position, normal, RGBA and organ id: 32 bytes. Units metres. */
typedef struct cs_vertex { float x,y,z,nx,ny,nz; uint32_t rgba,organ_id; } cs_vertex;
typedef struct cs_mesh_request { uint32_t struct_size; int32_t day; float fraction; int32_t lod,frame; uint64_t organ_group_mask; uint32_t flags; } cs_mesh_request;
typedef struct cs_mesh_view { uint32_t struct_size; uint64_t vertex_count,index_count; const cs_vertex* vertices; const uint32_t* indices; float bounds[6]; uint64_t lease; } cs_mesh_view;
CS_API cs_status CS_CALL cs_sim_get_mesh(cs_sim* sim, const cs_mesh_request* req, cs_mesh_view* out);
#ifdef __cplusplus
}
#endif
#endif
