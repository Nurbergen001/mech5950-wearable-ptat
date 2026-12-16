#set VDD AVDD
#set GND AVSS
set SUB 0
set OPATH lvs/ext
load ../design/JNW_GR07_SKY130A/wearable_ptat_core.mag

extract path ${OPATH}
extract all
ext2spice lvs
ext2spice -p ${OPATH} -o lvs/wearable_ptat_core.spi
quit
