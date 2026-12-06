from task269_line import build_unit


ID = "v2_spearman_steppe_nomad"


def build(raw_dir, threads=2):
    return build_unit(ID, raw_dir, threads)
