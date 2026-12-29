#ifndef MICROGRID_INA226_H
#define MICROGRID_INA226_H

#include "stm32f10x.h"

/* Pass an unshifted 7-bit address. The driver handles bit 0 (R/W). */
#define INA226_ADDR_DEFAULT   0x40u
#define INA226_ADDR_LAST      0x4Fu
#define INA226_REG_SHUNT      0x01u
#define INA226_REG_BUS        0x02u
#define INA226_REG_MFR        0xFEu
#define INA226_REG_DIE        0xFFu

enum {
    INA226_OK = 0,
    INA226_NO_ACK = -1,
    INA226_BAD_ID = -2,
    INA226_TIMEOUT = -3,
    INA226_BUS_ERROR = -4,
    INA226_BAD_ARG = -5,
    INA226_SHUNT_LIMIT = -6
};

typedef struct {
    float bus_V;        /* Voltage on VBS relative to GND */
    float shunt_mV;     /* Signed IN+ minus IN- */
    float current_A;    /* Signed shunt current */
    float power_W;      /* VBS voltage times signed current */
} INA226_Sample;

int INA226_ReadReg(I2C_TypeDef *bus, uint8_t addr7, uint8_t reg, uint16_t *value);
int INA226_Identify(I2C_TypeDef *bus, uint8_t addr7, uint16_t *mfr, uint16_t *die);
int INA226_ReadSample(I2C_TypeDef *bus, uint8_t addr7, float shunt_ohm,
                      INA226_Sample *out);
#endif
