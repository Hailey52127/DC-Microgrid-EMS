
#include "stm32f10x.h"
#include "stm32f10x_rcc.h"
#include "stm32f10x_gpio.h"
#include "stm32f10x_usart.h"
#include "stm32f10x_i2c.h"

#include "delay.h"
#include "usart.h"
#include "bh1750.h"
#include "ina226.h"

/*==================== USART1初始化 ====================*/

static void Test_UART_Init(void)
{
    GPIO_InitTypeDef gpio;

    USART_InitTypeDef uart;

    RCC_APB2PeriphClockCmd(
        RCC_APB2Periph_GPIOA |
        RCC_APB2Periph_USART1,
        ENABLE
    );

    /* PA9 TX */

    gpio.GPIO_Pin = GPIO_Pin_9;

    gpio.GPIO_Speed = GPIO_Speed_50MHz;

    gpio.GPIO_Mode = GPIO_Mode_AF_PP;

    GPIO_Init(GPIOA, &gpio);

    /* PA10 RX */

    gpio.GPIO_Pin = GPIO_Pin_10;

    gpio.GPIO_Mode = GPIO_Mode_IN_FLOATING;

    GPIO_Init(GPIOA, &gpio);

    /* 串口参数 */

    uart.USART_BaudRate = 115200;

    uart.USART_WordLength = USART_WordLength_8b;

    uart.USART_StopBits = USART_StopBits_1;

    uart.USART_Parity = USART_Parity_No;

    uart.USART_HardwareFlowControl =
        USART_HardwareFlowControl_None;

    uart.USART_Mode =
        USART_Mode_Tx | USART_Mode_Rx;

    USART_Init(USART1, &uart);

    USART_Cmd(USART1, ENABLE);
}

/*==================== I2C1初始化 ====================*/

static void Test_I2C_Init(void)
{
    GPIO_InitTypeDef gpio;

    I2C_InitTypeDef cfg;

    RCC_APB2PeriphClockCmd(
        RCC_APB2Periph_GPIOB,
        ENABLE
    );

    RCC_APB1PeriphClockCmd(
        RCC_APB1Periph_I2C1,
        ENABLE
    );

    I2C_DeInit(I2C1);

    /* PB6 SCL，PB7 SDA */

    gpio.GPIO_Pin =
        GPIO_Pin_6 | GPIO_Pin_7;

    gpio.GPIO_Speed = GPIO_Speed_50MHz;

    gpio.GPIO_Mode = GPIO_Mode_AF_OD;

    GPIO_Init(GPIOB, &gpio);

    /* I2C参数 */

    cfg.I2C_ClockSpeed = 100000;

    cfg.I2C_Mode = I2C_Mode_I2C;

    cfg.I2C_DutyCycle = I2C_DutyCycle_2;

    cfg.I2C_OwnAddress1 = 0;

    cfg.I2C_Ack = I2C_Ack_Enable;

    cfg.I2C_AcknowledgedAddress =
        I2C_AcknowledgedAddress_7bit;

    I2C_Init(I2C1, &cfg);

    I2C_Cmd(I2C1, ENABLE);
}

/*==================== 参数配置 ====================*/

/* INA226采样电阻 R100 */
#define SHUNT_OHM 0.100f

/*==================== 数据格式转换 ====================*/

static long micro(float x)
{
    x *= 1000000.0f;

    return (long)(
        x >= 0.0f ?
        x + 0.5f :
        x - 0.5f
    );
}

/*==================== 联合数据采集 ====================*/

static void SampleOnce(void)
{
    static int light_ready = 0;

    INA226_Sample s;

    uint16_t mfr;
    uint16_t die;
    uint16_t lux = 0;

    int pv;
    int bh = BH_OK;

    float voltage;

    /*========================================
      第一部分：BH1750光照采集
    ========================================*/

    if (!light_ready)
    {
        bh = BH1750_Init();

        light_ready = (bh == BH_OK);
    }

    if (light_ready)
    {
        bh = BH1750_ReadLux(&lux);
    }

    /* 光照传感器通信异常恢复 */

    if (bh != BH_OK && bh != BH_SATURATED)
    {
        light_ready = 0;

        Test_I2C_Init();
    }

    /*========================================
      第二部分：INA226光伏数据采集
    ========================================*/

    pv = INA226_Identify(
        I2C1,
        INA226_ADDR_DEFAULT,
        &mfr,
        &die
    );

    if (pv == INA226_OK)
    {
        pv = INA226_ReadSample(
            I2C1,
            INA226_ADDR_DEFAULT,
            SHUNT_OHM,
            &s
        );
    }

    /* INA226通信异常恢复 */

    if (pv == INA226_TIMEOUT ||
        pv == INA226_BUS_ERROR)
    {
        Test_I2C_Init();
    }

    /*========================================
      第三部分：发送光伏数据
    ========================================*/

    if (pv == INA226_OK)
    {
        /* 光伏板输出电压 */

        voltage = s.bus_V +
                  s.shunt_mV * 0.001f;

        /* 发送JSON前半部分 */

        My_USART_Printf(
            USART1,

            "{\"pv_voltage\":%lde-6,"
            "\"pv_current\":%lde-6,"
            "\"pv_power\":%lde-6,"
            "\"load_v\":%lde-6,",

            micro(voltage),

            micro(s.current_A),

            micro(voltage * s.current_A),

            micro(s.bus_V)
        );
    }
    else
    {
        /* 光伏采集失败 */

        My_USART_Printf(
            USART1,

            "{\"pv_voltage\":null,"
            "\"pv_current\":null,"
            "\"pv_power\":null,"
            "\"load_v\":null,"
            "\"ina_error\":%d,",

            pv
        );
    }

    /*========================================
      第四部分：发送光照数据
    ========================================*/

    if (bh == BH_OK)
    {
        My_USART_Printf(
            USART1,

            "\"light\":%u}\r\n",

            (unsigned int)lux
        );
    }
    else
    {
        /* 光照采集失败 */

        My_USART_Printf(
            USART1,

            "\"light\":null,"
            "\"bh_error\":%d}\r\n",

            bh
        );
    }
}

/*==================== 主函数 ====================*/

int main(void)
{
    uint32_t start;
    uint32_t elapsed;

    /* 系统初始化 */

    Delay_Init();

    Test_UART_Init();

    Test_I2C_Init();

    Delay(50);

    while (1)
    {
        /* 记录采集开始时间 */

        start = GetTick();

        /* 联合采集并发送数据 */

        SampleOnce();

        /* 计算本次采集耗时 */

        elapsed = GetTick() - start;

        /* 保持约1秒的采集周期 */

        if (elapsed < 1000u)
        {
            Delay(1000u - elapsed);
        }
    }
}

