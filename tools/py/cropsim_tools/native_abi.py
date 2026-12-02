"""Generated from Clang C AST. Do not edit."""
import ctypes as ct


class cs_buffer_view(ct.Structure):
    pass

class cs_column(ct.Structure):
    pass

class cs_context_desc(ct.Structure):
    pass

class cs_mesh_request(ct.Structure):
    pass

class cs_mesh_view(ct.Structure):
    pass

class cs_point_xyzc(ct.Structure):
    pass

class cs_scan_point(ct.Structure):
    pass

class cs_table_view(ct.Structure):
    pass

class cs_vertex(ct.Structure):
    pass

cs_buffer_view._fields_ = [
    ('struct_size', ct.c_uint32),
    ('element_size', ct.c_uint32),
    ('element_count', ct.c_uint64),
    ('data', ct.c_void_p),
    ('lease', ct.c_uint64),
]

cs_column._fields_ = [
    ('name', ct.POINTER(ct.c_char)),
    ('unit', ct.POINTER(ct.c_char)),
    ('type', ct.c_uint32),
    ('stride', ct.c_uint32),
    ('data', ct.c_void_p),
]

cs_context_desc._fields_ = [
    ('struct_size', ct.c_uint32),
    ('worker_threads', ct.c_uint32),
    ('log_dir', ct.POINTER(ct.c_char)),
    ('log_level', ct.c_int32),
    ('memory_budget_bytes', ct.c_uint64),
]

cs_mesh_request._fields_ = [
    ('struct_size', ct.c_uint32),
    ('day', ct.c_int32),
    ('fraction', ct.c_float),
    ('lod', ct.c_int32),
    ('frame', ct.c_int32),
    ('organ_group_mask', ct.c_uint64),
    ('flags', ct.c_uint32),
]

cs_mesh_view._fields_ = [
    ('struct_size', ct.c_uint32),
    ('vertex_count', ct.c_uint64),
    ('index_count', ct.c_uint64),
    ('vertices', ct.POINTER(cs_vertex)),
    ('indices', ct.POINTER(ct.c_uint32)),
    ('bounds', ct.c_float * 6),
    ('lease', ct.c_uint64),
]

cs_point_xyzc._fields_ = [
    ('x', ct.c_float),
    ('y', ct.c_float),
    ('z', ct.c_float),
    ('rgba', ct.c_uint32),
]

cs_scan_point._fields_ = [
    ('x', ct.c_double),
    ('y', ct.c_double),
    ('z', ct.c_double),
    ('intensity', ct.c_float),
    ('organ_id', ct.c_uint32),
    ('organ_class', ct.c_uint16),
    ('day', ct.c_uint16),
]

cs_table_view._fields_ = [
    ('struct_size', ct.c_uint32),
    ('row_count', ct.c_uint64),
    ('column_count', ct.c_uint32),
    ('columns', ct.POINTER(cs_column)),
    ('lease', ct.c_uint64),
]

cs_vertex._fields_ = [
    ('x', ct.c_float),
    ('y', ct.c_float),
    ('z', ct.c_float),
    ('nx', ct.c_float),
    ('ny', ct.c_float),
    ('nz', ct.c_float),
    ('rgba', ct.c_uint32),
    ('organ_id', ct.c_uint32),
]

SIGNATURES = {
    'cs_abi_version': (ct.c_uint32, []),
    'cs_build_info': (ct.POINTER(ct.c_char), []),
    'cs_bundle_load': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_char), ct.POINTER(ct.c_void_p)]),
    'cs_bundle_save': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_char), ct.POINTER(ct.c_char)]),
    'cs_context_create': (ct.c_int32, [ct.POINTER(cs_context_desc), ct.POINTER(ct.c_void_p)]),
    'cs_context_destroy': (None, [ct.c_void_p]),
    'cs_debug_log': (ct.c_int32, [ct.c_void_p, ct.c_int32, ct.POINTER(ct.c_char), ct.c_int32]),
    'cs_debug_make_points': (ct.c_int32, [ct.c_void_p, ct.c_uint64, ct.c_uint64, ct.c_int32, ct.POINTER(cs_buffer_view)]),
    'cs_export_cloud': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_char), ct.POINTER(ct.c_char)]),
    'cs_export_mesh': (ct.c_int32, [ct.c_void_p, ct.POINTER(cs_mesh_request), ct.POINTER(ct.c_char), ct.POINTER(ct.c_char)]),
    'cs_export_organs': (ct.c_int32, [ct.c_void_p, ct.c_int32, ct.POINTER(ct.c_char), ct.POINTER(ct.c_char)]),
    'cs_export_rsml': (ct.c_int32, [ct.c_void_p, ct.c_int32, ct.POINTER(ct.c_char)]),
    'cs_job_cancel': (None, [ct.c_void_p]),
    'cs_job_destroy': (None, [ct.c_void_p]),
    'cs_job_progress': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_float)]),
    'cs_job_status': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_int32)]),
    'cs_job_wait': (ct.c_int32, [ct.c_void_p, ct.c_uint32]),
    'cs_last_error_message': (ct.c_int32, [ct.POINTER(ct.c_char), ct.c_size_t, ct.POINTER(ct.c_size_t)]),
    'cs_lease_release': (None, [ct.c_void_p, ct.c_uint64]),
    'cs_scan_create': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_char), ct.POINTER(ct.c_void_p)]),
    'cs_scan_destroy': (None, [ct.c_void_p]),
    'cs_scan_display_points': (ct.c_int32, [ct.c_void_p, ct.c_int32, ct.c_int32, ct.POINTER(cs_buffer_view)]),
    'cs_scan_points': (ct.c_int32, [ct.c_void_p, ct.POINTER(cs_buffer_view)]),
    'cs_scan_run': (ct.c_int32, [ct.c_void_p, ct.c_void_p, ct.c_int32, ct.c_int32, ct.POINTER(ct.c_void_p)]),
    'cs_scan_stats': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_char), ct.c_size_t, ct.POINTER(ct.c_size_t)]),
    'cs_set_log_callback': (ct.c_int32, [ct.c_void_p, ct.c_void_p, ct.c_void_p]),
    'cs_sim_create': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_char), ct.POINTER(ct.c_void_p)]),
    'cs_sim_current_day': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_int32)]),
    'cs_sim_destroy': (None, [ct.c_void_p]),
    'cs_sim_get_diagnostics': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_char), ct.c_size_t, ct.POINTER(ct.c_size_t)]),
    'cs_sim_get_mesh': (ct.c_int32, [ct.c_void_p, ct.POINTER(cs_mesh_request), ct.POINTER(cs_mesh_view)]),
    'cs_sim_last_day': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_int32)]),
    'cs_sim_metrics_json': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_char), ct.c_size_t, ct.POINTER(ct.c_size_t)]),
    'cs_sim_metrics_table': (ct.c_int32, [ct.c_void_p, ct.POINTER(cs_table_view)]),
    'cs_sim_organ_table': (ct.c_int32, [ct.c_void_p, ct.c_int32, ct.POINTER(cs_table_view)]),
    'cs_sim_parameter_json': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_char), ct.c_size_t, ct.POINTER(ct.c_size_t)]),
    'cs_sim_parameter_table': (ct.c_int32, [ct.c_void_p, ct.POINTER(cs_table_view)]),
    'cs_sim_run_to': (ct.c_int32, [ct.c_void_p, ct.c_int32]),
    'cs_sim_run_to_async': (ct.c_int32, [ct.c_void_p, ct.c_int32, ct.POINTER(ct.c_void_p)]),
    'cs_sim_snapshot_json': (ct.c_int32, [ct.c_void_p, ct.c_int32, ct.POINTER(ct.c_char), ct.c_size_t, ct.POINTER(ct.c_size_t)]),
    'cs_sim_stage_table': (ct.c_int32, [ct.c_void_p, ct.POINTER(cs_table_view)]),
    'cs_sim_state_hash': (ct.c_int32, [ct.c_void_p, ct.c_int32, ct.POINTER(ct.c_uint8)]),
    'cs_template_hash': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_char), ct.POINTER(ct.c_char), ct.POINTER(ct.c_uint8)]),
    'cs_template_options': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_char), ct.POINTER(ct.c_char), ct.POINTER(ct.c_char), ct.c_size_t, ct.POINTER(ct.c_size_t)]),
    'cs_template_validate': (ct.c_int32, [ct.c_void_p, ct.POINTER(ct.c_char), ct.POINTER(ct.c_char), ct.c_size_t, ct.POINTER(ct.c_size_t)]),
}

def bind(library):
    for name, (result, args) in SIGNATURES.items():
        function = getattr(library, name)
        function.restype = result
        function.argtypes = args
    return library
