/* STM32F103, hardware I2C, single master, foreground polling.
 * Original i2c.c is unchanged. Only INA226 16-bit reads use this path.
 * References: ST AN2824 section 1.2.1, TI INA226 register map.
 */
#include "ina226.h"
#include "delay.h"

#define WAIT_MS  10u
#define BUS_GUARD  150000u
#define ERROR_BITS (I2C_SR1_BERR | I2C_SR1_ARLO | I2C_SR1_OVR)

static int wait_event(I2C_TypeDef *bus, uint16_t flag)
{
    uint32_t start = GetTick();
    uint32_t guard = BUS_GUARD;
    uint16_t sr;
    do {
        sr = bus->SR1;
        if ((sr & ERROR_BITS) != 0u) return INA226_BUS_ERROR;
        if ((sr & I2C_SR1_AF) != 0u) return INA226_NO_ACK;
        if ((sr & flag) != 0u) return INA226_OK;
    } while (--guard != 0u && (uint32_t)(GetTick() - start) < WAIT_MS);
    return INA226_TIMEOUT;
}

static int wait_idle(I2C_TypeDef *bus)
{
    uint32_t start = GetTick();
    uint32_t guard = BUS_GUARD;
    do {
        if ((bus->CR1 & I2C_CR1_STOP) == 0u &&
            (bus->SR2 & I2C_SR2_BUSY) == 0u) return INA226_OK;
    } while (--guard != 0u && (uint32_t)(GetTick() - start) < WAIT_MS);
    return INA226_TIMEOUT;
}

static void clear_addr(I2C_TypeDef *bus)
{
    (void)bus->SR1;
    (void)bus->SR2;
}

static int start_address(I2C_TypeDef *bus, uint8_t address_byte)
{
    int rc;
    bus->CR1 |= I2C_CR1_START;
    rc = wait_event(bus, I2C_SR1_SB);
    if (rc != INA226_OK) return rc;
    bus->DR = address_byte;
    return wait_event(bus, I2C_SR1_ADDR);
}

static int abort_transfer(I2C_TypeDef *bus, int rc)
{
    if ((bus->SR2 & I2C_SR2_MSL) != 0u) bus->CR1 |= I2C_CR1_STOP;
    bus->SR1 = (uint16_t)~(ERROR_BITS | I2C_SR1_AF);
    if (wait_idle(bus) != INA226_OK) return INA226_TIMEOUT;
    bus->CR1 &= (uint16_t)~I2C_CR1_POS;
    bus->CR1 |= I2C_CR1_ACK;
    return rc;
}

int INA226_ReadReg(I2C_TypeDef *bus, uint8_t addr7, uint8_t reg, uint16_t *value)
{
    int rc;
    uint32_t mask;
    uint8_t addr8, high, low;
    if (bus == 0 || value == 0 || addr7 < INA226_ADDR_DEFAULT ||
        addr7 > INA226_ADDR_LAST) return INA226_BAD_ARG;

    addr8 = (uint8_t)(addr7 << 1);
    rc = wait_idle(bus);
    if (rc != INA226_OK) return rc;
    bus->CR1 &= (uint16_t)~I2C_CR1_POS;
    bus->CR1 |= I2C_CR1_ACK;

    /* Write the register pointer. No data register is modified. */
    rc = start_address(bus, addr8);
    if (rc != INA226_OK) return abort_transfer(bus, rc);
    clear_addr(bus);
    rc = wait_event(bus, I2C_SR1_TXE);
    if (rc != INA226_OK) return abort_transfer(bus, rc);
    bus->DR = reg;
    rc = wait_event(bus, I2C_SR1_BTF);
    if (rc != INA226_OK) return abort_transfer(bus, rc);

    /* Repeated START. On F1 exactly two bytes need POS and ACK before ADDR clear. */
    bus->CR1 |= I2C_CR1_POS | I2C_CR1_ACK;
    rc = start_address(bus, (uint8_t)(addr8 | 1u));
    if (rc != INA226_OK) return abort_transfer(bus, rc);
    mask = __get_PRIMASK();
    __disable_irq();
    clear_addr(bus);
    bus->CR1 &= (uint16_t)~I2C_CR1_ACK;
    __set_PRIMASK(mask);

    rc = wait_event(bus, I2C_SR1_BTF);
    if (rc != INA226_OK) return abort_transfer(bus, rc);
    mask = __get_PRIMASK();
    __disable_irq();
    bus->CR1 |= I2C_CR1_STOP;
    high = (uint8_t)bus->DR;
    low = (uint8_t)bus->DR;
    __set_PRIMASK(mask);

    rc = wait_idle(bus);
    if (rc != INA226_OK) return rc;
    bus->CR1 &= (uint16_t)~I2C_CR1_POS;
    bus->CR1 |= I2C_CR1_ACK;
    *value = (uint16_t)(((uint16_t)high << 8) | low);
    return INA226_OK;
}

int INA226_Identify(I2C_TypeDef *bus, uint8_t addr7, uint16_t *mfr, uint16_t *die)
{
    int rc;
    if (mfr == 0 || die == 0) return INA226_BAD_ARG;
    *mfr = 0u;
    *die = 0u;
    rc = INA226_ReadReg(bus, addr7, INA226_REG_MFR, mfr);
    if (rc != INA226_OK) return rc;
    rc = INA226_ReadReg(bus, addr7, INA226_REG_DIE, die);
    if (rc != INA226_OK) return rc;
    if (*mfr != 0x5449u || (*die & 0xFFF0u) != 0x2260u) return INA226_BAD_ID;
    return INA226_OK;
}

/* For later use after wiring VBS and the shunt. Assumes power-on continuous
 * conversion. Computes from shunt voltage; does not use calibration register.
 * The two sequential samples are not guaranteed to belong to the same cycle.
 */
int INA226_ReadSample(I2C_TypeDef *bus, uint8_t addr7, float shunt_ohm,
                      INA226_Sample *out)
{
    uint16_t v, s;
    int32_t signed_s;
    int rc;
    if (out == 0 || !(shunt_ohm > 0.0f)) return INA226_BAD_ARG;
    rc = INA226_ReadReg(bus, addr7, INA226_REG_BUS, &v);
    if (rc != INA226_OK) return rc;
    rc = INA226_ReadReg(bus, addr7, INA226_REG_SHUNT, &s);
    if (rc != INA226_OK) return rc;
    if (s == 0x7FFFu || s == 0x8000u) return INA226_SHUNT_LIMIT;
    signed_s = (s & 0x8000u) ? (int32_t)s - 65536L : (int32_t)s;
    out->bus_V = (float)v * 0.00125f;
    out->shunt_mV = (float)signed_s * 0.0025f;
    out->current_A = out->shunt_mV * 0.001f / shunt_ohm;
    out->power_W = out->bus_V * out->current_A;
    return INA226_OK;
}
