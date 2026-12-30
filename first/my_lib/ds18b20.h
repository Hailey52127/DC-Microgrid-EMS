#ifndef MICROGRID_DS18B20_H
#define MICROGRID_DS18B20_H

#include "stm32f10x.h"

/* DS18B20初始化 */
void DS18B20_Init(void);

/* 读取温度，原始单位为1/16摄氏度 */
int DS18B20_Read(int16_t *raw);

#endif
