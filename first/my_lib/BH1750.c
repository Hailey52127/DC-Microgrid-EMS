#include "bh1750.h"
#include "delay.h"

/*==================== 错误标志 ====================*/

#define ERR_BITS (I2C_SR1_BERR | \
                  I2C_SR1_ARLO | \
                  I2C_SR1_OVR)

/*==================== 等待I2C事件 ====================*/

static int wait_flag(uint16_t flag)
{
    uint32_t start = GetTick();
    uint32_t guard = 150000u;
    uint16_t sr;

    do
    {
        /* 等待总线空闲 */
        if (flag == 0)
        {
            if (!(I2C1->CR1 & I2C_CR1_STOP) &&
                !(I2C1->SR2 & I2C_SR2_BUSY))
            {
                return BH_OK;
            }
        }
        else
        {
            sr = I2C1->SR1;

            /* 总线异常 */
            if (sr & ERR_BITS)
            {
                return BH_BUS_ERROR;
            }

            /* 从机无应答 */
            if (sr & I2C_SR1_AF)
            {
                return BH_NACK;
            }

            /* 事件发生 */
            if (sr & flag)
            {
                return BH_OK;
            }
        }

    } while (--guard &&
            (uint32_t)(GetTick() - start) < 10u);

    return BH_TIMEOUT;
}

/*==================== 结束通信 ====================*/

static int finish(int rc)
{
    if (rc != BH_OK)
    {
        if (I2C1->SR2 & I2C_SR2_MSL)
        {
            I2C1->CR1 |= I2C_CR1_STOP;
        }

        I2C1->SR1 =
            (uint16_t)~(ERR_BITS | I2C_SR1_AF);
    }

    if (wait_flag(0) != BH_OK)
    {
        return BH_TIMEOUT;
    }

    /* 恢复ACK和POS状态 */

    I2C1->CR1 &= (uint16_t)~I2C_CR1_POS;

    I2C1->CR1 |= I2C_CR1_ACK;

    return rc;
}

/*==================== 开始通信 ====================*/

static int begin(uint8_t read)
{
    int rc = wait_flag(0);

    if (rc != BH_OK)
    {
        return rc;
    }

    I2C1->CR1 &= (uint16_t)~I2C_CR1_POS;

    I2C1->CR1 |= I2C_CR1_ACK;

    if (read)
    {
        I2C1->CR1 |= I2C_CR1_POS;
    }

    /* 发送起始信号 */

    I2C1->CR1 |= I2C_CR1_START;

    rc = wait_flag(I2C_SR1_SB);

    if (rc != BH_OK)
    {
        return finish(rc);
    }

    /* 发送设备地址 */

    I2C1->DR = (BH1750_ADDR << 1) | read;

    rc = wait_flag(I2C_SR1_ADDR);

    if (rc != BH_OK)
    {
        return finish(rc);
    }

    return BH_OK;
}

/*==================== BH1750初始化 ====================*/

int BH1750_Init(void)
{
    int rc = begin(0);

    if (rc != BH_OK)
    {
        return rc;
    }

    /* 清除ADDR标志 */

    (void)I2C1->SR1;
    (void)I2C1->SR2;

    rc = wait_flag(I2C_SR1_TXE);

    if (rc != BH_OK)
    {
        return finish(rc);
    }

    /* 连续高分辨率测量模式 */

    I2C1->DR = 0x10u;

    rc = wait_flag(I2C_SR1_BTF);

    if (rc != BH_OK)
    {
        return finish(rc);
    }

    /* 发送停止信号 */

    I2C1->CR1 |= I2C_CR1_STOP;

    rc = finish(BH_OK);

    /* 等待首次测量完成 */

    if (rc == BH_OK)
    {
        Delay(200);
    }

    return rc;
}

/*==================== 读取光照强度 ====================*/

int BH1750_ReadLux(uint16_t *lux)
{
    uint32_t mask;
    uint16_t raw;

    uint8_t hi;
    uint8_t lo;

    int rc;

    if (!lux)
    {
        return BH_BAD_ARG;
    }

    /* 开始读取 */

    rc = begin(1);

    if (rc != BH_OK)
    {
        return rc;
    }

    /* STM32F1双字节接收时序 */

    mask = __get_PRIMASK();

    __disable_irq();

    (void)I2C1->SR1;
    (void)I2C1->SR2;

    I2C1->CR1 &= (uint16_t)~I2C_CR1_ACK;

    __set_PRIMASK(mask);

    /* 等待两个字节接收完成 */

    rc = wait_flag(I2C_SR1_BTF);

    if (rc != BH_OK)
    {
        return finish(rc);
    }

    mask = __get_PRIMASK();

    __disable_irq();

    /* 发送停止信号 */

    I2C1->CR1 |= I2C_CR1_STOP;

    /* 读取高字节和低字节 */

    hi = (uint8_t)I2C1->DR;

    lo = (uint8_t)I2C1->DR;

    __set_PRIMASK(mask);

    rc = finish(BH_OK);

    if (rc != BH_OK)
    {
        return rc;
    }

    /* 合并16位原始数据 */

    raw = ((uint16_t)hi << 8) | lo;

    /* 满量程判断 */

    if (raw == 0xFFFFu)
    {
        return BH_SATURATED;
    }

    /*
     * 光照强度 = 原始数据 / 1.2
     * 使用整数运算并四舍五入
     */

    *lux = (uint16_t)(
        ((uint32_t)raw * 5u + 3u) / 6u
    );

    return BH_OK;
}


