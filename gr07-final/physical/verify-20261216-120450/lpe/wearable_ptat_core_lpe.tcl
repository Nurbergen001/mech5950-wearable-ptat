#set VDD AVDD
#set GND AVSS
#set SUB 0

set OPATH lpe/ext

load ../design/JNW_GR07_SKY130A/wearable_ptat_core.mag

flatten wearable_ptat_core_flat
load wearable_ptat_core_flat

select top cell
extract path ${OPATH}
extract all
#ext2sim labels on
#ext2sim -p ${OPATH}
ext2spice lvs
#ext2spice format ngspice
#ext2spice resistor off
ext2spice cthresh 0.01
ext2spice -p ${OPATH} -o lpe/wearable_ptat_core_lpe.spi
quit
