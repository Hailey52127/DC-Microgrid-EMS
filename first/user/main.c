#include "stm32f10x.h"
#include "stm32f10x_rcc.h"
#include "stm32f10x_gpio.h"
#include "stm32f10x_usart.h"
#include "stm32f10x_i2c.h"
#include "delay.h"
#include "usart.h"
#include "bh1750.h"
#include "ina226.h"
#include "ds18b20.h"

static void Test_UART_Init(void)
{
    GPIO_InitTypeDef gpio;
    USART_InitTypeDef uart;
    RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOA | RCC_APB2Periph_USART1, ENABLE);
    gpio.GPIO_Pin = GPIO_Pin_9;
    gpio.GPIO_Speed = GPIO_Speed_50MHz;
    gpio.GPIO_Mode = GPIO_Mode_AF_PP;
    GPIO_Init(GPIOA, &gpio);
    gpio.GPIO_Pin = GPIO_Pin_10;
    gpio.GPIO_Mode = GPIO_Mode_IN_FLOATING;
    GPIO_Init(GPIOA, &gpio);
    uart.USART_BaudRate = 115200;
    uart.USART_WordLength = USART_WordLength_8b;
    uart.USART_StopBits = USART_StopBits_1;
    uart.USART_Parity = USART_Parity_No;
    uart.USART_HardwareFlowControl = USART_HardwareFlowControl_None;
    uart.USART_Mode = USART_Mode_Tx | USART_Mode_Rx;
    USART_Init(USART1, &uart);
    USART_Cmd(USART1, ENABLE);
}

static void Test_I2C_Init(void)
{
    GPIO_InitTypeDef gpio;
    I2C_InitTypeDef cfg;
    RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOB, ENABLE);
    RCC_APB1PeriphClockCmd(RCC_APB1Periph_I2C1, ENABLE);
    I2C_DeInit(I2C1);
    gpio.GPIO_Pin = GPIO_Pin_6 | GPIO_Pin_7;
    gpio.GPIO_Speed = GPIO_Speed_50MHz;
    gpio.GPIO_Mode = GPIO_Mode_AF_OD;
    GPIO_Init(GPIOB, &gpio);
    cfg.I2C_ClockSpeed = 100000;
    cfg.I2C_Mode = I2C_Mode_I2C;
    cfg.I2C_DutyCycle = I2C_DutyCycle_2;
    cfg.I2C_OwnAddress1 = 0;
    cfg.I2C_Ack = I2C_Ack_Enable;
    cfg.I2C_AcknowledgedAddress = I2C_AcknowledgedAddress_7bit;
    I2C_Init(I2C1, &cfg);
    I2C_Cmd(I2C1, ENABLE);
}

#define SHUNT_OHM 0.100f

static long micro(float x)
{
    x *= 1000000.0f;
    return (long)(x >= 0.0f ? x + 0.5f : x - 0.5f);
}

static void SampleOnce(void)
{
    static int light_ready = 0;
    INA226_Sample s;
    uint16_t mfr, die, lux = 0;
    int pv, bh = BH_OK;
    float voltage;
    int16_t raw = 0;
    unsigned int mag;
    int ds;
    uint32_t t0, dt;

    if (!light_ready) {
        bh = BH1750_Init();
        light_ready = (bh == BH_OK);
    }
    /* Keep optical and electrical reads on a steady cadence after a failed temperature conversion. */
    t0 = GetTick();
    ds = DS18B20_Read(&raw);
    dt = GetTick() - t0;
    if (dt < 820u) Delay(820u - dt);

    if (light_ready) bh = BH1750_ReadLux(&lux);

    if (bh != BH_OK && bh != BH_SATURATED) {
        light_ready = 0;
        Test_I2C_Init();
    }

    pv = INA226_Identify(I2C1, INA226_ADDR_DEFAULT, &mfr, &die);
    if (pv == INA226_OK) {
        pv = INA226_ReadSample(I2C1, INA226_ADDR_DEFAULT, SHUNT_OHM, &s);
    }
    if (pv == INA226_TIMEOUT || pv == INA226_BUS_ERROR) {
        Test_I2C_Init();
    }

    /* One JSON line in three writes. Keep each printf under 128 bytes. */
    if (pv == INA226_OK) {
        voltage = s.bus_V + s.shunt_mV * 0.001f;
        My_USART_Printf(USART1,
            "{\"pv_voltage\":%lde-6,\"pv_current\":%lde-6,"
            "\"pv_power\":%lde-6,\"load_v\":%lde-6,",
            micro(voltage), micro(s.current_A),
            micro(voltage * s.current_A), micro(s.bus_V));
    } else {
        My_USART_Printf(USART1,
            "{\"pv_voltage\":null,\"pv_current\":null,"
            "\"pv_power\":null,\"load_v\":null,\"ina_error\":%d,", pv);
    }

    if (bh == BH_OK) {
        My_USART_Printf(USART1, "\"light\":%u,", (unsigned int)lux);
    } else {
        My_USART_Printf(USART1, "\"light\":null,\"bh_error\":%d,", bh);
    }

    if (ds == 0) {
        mag = (unsigned int)(raw < 0 ? -raw : raw);
        My_USART_Printf(USART1,
            "\"temperature\":%s%u.%04u}\r\n",
            raw < 0 ? "-" : "", mag / 16u, (mag % 16u) * 625u);
    } else {
        My_USART_Printf(USART1,
            "\"temperature\":null,\"temp_error\":%d}\r\n", ds);
    }
}

int main(void)
{
    uint32_t start, elapsed;

    Delay_Init();
    Test_UART_Init();
    Test_I2C_Init();
    DS18B20_Init();
    Delay(50);

    while (1) {
        start = GetTick();
        SampleOnce();
        elapsed = GetTick() - start;
        if (elapsed < 1000u) Delay(1000u - elapsed);
    }
}
