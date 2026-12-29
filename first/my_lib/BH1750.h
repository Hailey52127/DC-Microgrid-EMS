#ifndef BH1750_H
#define BH1750_H

#include "stm32f10x.h"

/* BH1750的7位地址 */
#define BH1750_ADDR 0x23u

/* 错误代码 */
enum
{
    BH_OK        = 0,
    BH_NACK      = -1,
    BH_BUS_ERROR = -2,
    BH_TIMEOUT   = -3,
    BH_SATURATED = -4,
    BH_BAD_ARG   = -5
};

/* 函数声明 */

int BH1750_Init(void);

int BH1750_ReadLux(uint16_t *lux);

#endif

