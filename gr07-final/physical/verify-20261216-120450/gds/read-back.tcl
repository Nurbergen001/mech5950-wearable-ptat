gds read /work/gr07-final/physical/verify-20261216-120450/gds/wearable_ptat_core.gds
load wearable_ptat_core
set children [cellname list children wearable_ptat_core]
puts "GDS_READBACK_CHILDREN: $children"
if {[lsearch -exact $children wearable_ptat_res_pair] < 0 || [lsearch -exact $children amplifier_rev2] < 0} {
    puts stderr "GDS hierarchy missing expected children"
    exit 1
}
puts "GDS_MAGIC_READBACK_PASS wearable_ptat_core"
quit -noprompt
