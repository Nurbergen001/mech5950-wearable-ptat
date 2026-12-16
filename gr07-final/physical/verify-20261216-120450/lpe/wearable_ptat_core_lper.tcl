#set VDD AVDD
#set GND AVSS
set SUB 0
set OPATH lpe/extr

load ../design/JNW_GR07_SKY130A/wearable_ptat_core.mag

flatten wearable_ptat_core_flat
load wearable_ptat_core_flat

cellname delete wearable_ptat_core

select top cell
extract path ${OPATH}
extract do resistance
extract do capacitance
extract do coupling
extract all
ext2sim labels on
ext2sim -p ${OPATH}
extresist tolerance 10
extresist all
ext2spice lvs
ext2spice cthresh 0.01
ext2spice extresist on
ext2spice -p ${OPATH} -o lpe/wearable_ptat_core_lper.spi
quit
