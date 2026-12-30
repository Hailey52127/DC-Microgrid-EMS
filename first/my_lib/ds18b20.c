#include "ds18b20.h"
#include "stm32f10x_rcc.h"
#include "stm32f10x_gpio.h"
#include "delay.h"

/*==================== 引脚定义 ====================*/

#define DQ_HIGH() ((GPIOB->IDR & GPIO_Pin_12) != 0)

#define MODE_MASK (15UL << 16)

static uint32_t period;
static uint32_t ticks_us;

/*==================== 拉低总线 ====================*/

static void low(void)
{
    GPIOB->BRR = GPIO_Pin_12;

    /* PB12配置为开漏输出 */
    GPIOB->CRH =
        (GPIOB->CRH & ~MODE_MASK) |
        (6UL << 16);
}

/*==================== 释放总线 ====================*/

static void release_dq(void)
{
    GPIOB->BSRR = GPIO_Pin_12;

    /* PB12配置为内部上拉输入 */
    GPIOB->CRH =
        (GPIOB->CRH & ~MODE_MASK) |
        (8UL << 16);
}

/*==================== 初始化 ====================*/

void DS18B20_Init(void)
{
    Delay_Init();

    RCC_APB2PeriphClockCmd(
        RCC_APB2Periph_GPIOB,
        ENABLE
    );

    release_dq();

    /* 使用现有的1ms SysTick */
    period = SysTick->LOAD + 1u;

    ticks_us = period / 1000u;

    Delay(20);
}

/*==================== 短时间精确延时 ====================*/

/*
 * 用于单总线关键通信时序
 * 不依赖SysTick中断计数
 */

static void wait_from(uint32_t start, uint32_t us)
{
    uint32_t now;
    uint32_t dt;
    uint32_t target = us * ticks_us;

    do
    {
        now = SysTick->VAL;

        dt = (start >= now)
             ? start - now
             : start + period - now;

    } while (dt < target);
}

/*==================== 总线复位 ====================*/

static int reset_bus(void)
{
    uint32_t mask;
    uint32_t start;

    int present;
    int risen;

    /* 检查总线空闲电平 */

    if (!DQ_HIGH())
    {
        return -1;
    }

    /* 发送复位脉冲 */

    low();

    DelayUs(510);

    mask = __get_PRIMASK();

    __disable_irq();

    release_dq();

    start = SysTick->VAL;

    /* 检查总线是否恢复高电平 */

    wait_from(start, 11);

    risen = DQ_HIGH();

    /* 检测传感器应答 */

    wait_from(start, 70);

    present = !DQ_HIGH();

    __set_PRIMASK(mask);

    DelayUs(430);

    if (!risen || !DQ_HIGH())
    {
        return -1;
    }

    return present ? 0 : -2;
}

/*==================== 单总线读写时隙 ====================*/

static uint8_t slot(uint8_t one)
{
    uint32_t mask = __get_PRIMASK();

    uint32_t start;

    uint8_t bit_value = 0;

    __disable_irq();

    low();

    start = SysTick->VAL;

    if (one)
    {
        /* 写1或读取数据 */

        wait_from(start, 2);

        release_dq();

        wait_from(start, 12);

        bit_value = DQ_HIGH();
    }
    else
    {
        /* 写0 */

        wait_from(start, 65);

        release_dq();
    }

    __set_PRIMASK(mask);

    DelayUs(one ? 55 : 15);

    return bit_value;
}

/*==================== 写一个字节 ====================*/

static void write_byte(uint8_t v)
{
    int i;

    for (i = 0; i < 8; ++i)
    {
        slot(v & 1u);

        v >>= 1;
    }
}

/*==================== 读一个字节 ====================*/

static uint8_t read_byte(void)
{
    int i;

    uint8_t v = 0;

    for (i = 0; i < 8; ++i)
    {
        v |= (uint8_t)(slot(1) << i);
    }

    return v;
}

/*==================== CRC8校验 ====================*/

static uint8_t crc8(const uint8_t *p)
{
    uint8_t crc = 0;

    int i;
    int j;

    for (i = 0; i < 8; ++i)
    {
        crc ^= p[i];

        for (j = 0; j < 8; ++j)
        {
            crc = (crc & 1u)
                  ? (crc >> 1) ^ 0x8Cu
                  : crc >> 1;
        }
    }

    return crc;
}

/*==================== 读取温度 ====================*/

int DS18B20_Read(int16_t *raw)
{
    uint8_t buf[9];

    int i;
    int rc;

    int16_t t;

    if (!raw || !ticks_us)
    {
        return -6;
    }

    /* 第一次复位 */

    rc = reset_bus();

    if (rc)
    {
        return rc;
    }

    /* 跳过ROM */

    write_byte(0xCC);

    /* 启动温度转换 */

    write_byte(0x44);

    /* 等待温度转换完成 */

    Delay(800);

    if (!slot(1))
    {
        return -3;
    }

    /* 第二次复位 */

    rc = reset_bus();

    if (rc)
    {
        return rc;
    }

    write_byte(0xCC);

    /* 读取暂存器 */

    write_byte(0xBE);

    for (i = 0; i < 9; ++i)
    {
        buf[i] = read_byte();
    }

    /* 数据校验 */

    if (crc8(buf) != buf[8])
    {
        return -4;
    }

    /* 配置寄存器检查 */

    if ((buf[4] & 0x9Fu) != 0x1Fu)
    {
        return -5;
    }

    /* 合并高低字节 */

    t = (int16_t)(
        ((uint16_t)buf[1] << 8) |
        buf[0]
    );

    /* 温度范围检查 */

    if (t < -880 || t > 2000)
    {
        return -5;
    }

    *raw = t;

    return 0;
}


