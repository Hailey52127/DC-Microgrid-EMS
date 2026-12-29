
//#include "stm32f10x.h"
//#include "delay.h"

///* TB6612FNG 引脚定义 */
//#define MOTOR_PWM_PIN       GPIO_Pin_0    // PA0
//#define MOTOR_IN1_PIN       GPIO_Pin_1    // PA1
//#define MOTOR_IN2_PIN       GPIO_Pin_2    // PA2
//#define MOTOR_STBY_PIN      GPIO_Pin_0    // PB0

///* PWM 参数 */
//#define PWM_PERIOD          999

///* 函数声明 */
//static void Motor_GPIO_Init(void);
//static void Motor_PWM_Init(void);
//static void Motor_SetSpeed(uint8_t speed);
//static void Motor_Forward(uint8_t speed);
//static void Motor_Reverse(uint8_t speed);
//static void Motor_Stop(void);


///* GPIO 初始化 */
//static void Motor_GPIO_Init(void)
//{
//    GPIO_InitTypeDef GPIO_InitStructure;

//    /* 开启 GPIOA、GPIOB 时钟 */
//    RCC_APB2PeriphClockCmd(
//        RCC_APB2Periph_GPIOA |
//        RCC_APB2Periph_GPIOB,
//        ENABLE
//    );

//    /* PA0：PWM 输出 */
//    GPIO_InitStructure.GPIO_Pin = MOTOR_PWM_PIN;
//    GPIO_InitStructure.GPIO_Mode = GPIO_Mode_AF_PP;
//    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
//    GPIO_Init(GPIOA, &GPIO_InitStructure);

//    /* PA1、PA2：方向控制 */
//    GPIO_InitStructure.GPIO_Pin =
//        MOTOR_IN1_PIN | MOTOR_IN2_PIN;
//    GPIO_InitStructure.GPIO_Mode = GPIO_Mode_Out_PP;
//    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
//    GPIO_Init(GPIOA, &GPIO_InitStructure);

//    /* PB0：STBY 使能控制 */
//    GPIO_InitStructure.GPIO_Pin = MOTOR_STBY_PIN;
//    GPIO_InitStructure.GPIO_Mode = GPIO_Mode_Out_PP;
//    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
//    GPIO_Init(GPIOB, &GPIO_InitStructure);

//    /* 初始化时关闭驱动 */
//    GPIO_ResetBits(GPIOB, MOTOR_STBY_PIN);

//    GPIO_ResetBits(GPIOA,
//        MOTOR_IN1_PIN | MOTOR_IN2_PIN);
//}


///* TIM2_CH1 PWM 初始化，输出引脚 PA0 */
//static void Motor_PWM_Init(void)
//{
//    TIM_TimeBaseInitTypeDef TIM_TimeBaseStructure;
//    TIM_OCInitTypeDef TIM_OCInitStructure;

//    /* 开启 TIM2 时钟 */
//    RCC_APB1PeriphClockCmd(RCC_APB1Periph_TIM2, ENABLE);

//    /* 定时器基础配置 */
//    TIM_TimeBaseStructure.TIM_Period = PWM_PERIOD;
//    TIM_TimeBaseStructure.TIM_Prescaler = 71;
//    TIM_TimeBaseStructure.TIM_ClockDivision =
//        TIM_CKD_DIV1;
//    TIM_TimeBaseStructure.TIM_CounterMode =
//        TIM_CounterMode_Up;

//    TIM_TimeBaseInit(TIM2, &TIM_TimeBaseStructure);

//    /* PWM 模式配置 */
//    TIM_OCStructInit(&TIM_OCInitStructure);

//    TIM_OCInitStructure.TIM_OCMode =
//        TIM_OCMode_PWM1;

//    TIM_OCInitStructure.TIM_OutputState =
//        TIM_OutputState_Enable;

//    TIM_OCInitStructure.TIM_Pulse = 0;

//    TIM_OCInitStructure.TIM_OCPolarity =
//        TIM_OCPolarity_High;

//    TIM_OC1Init(TIM2, &TIM_OCInitStructure);

//    /* 使能预装载 */
//    TIM_OC1PreloadConfig(
//        TIM2,
//        TIM_OCPreload_Enable
//    );

//    TIM_ARRPreloadConfig(TIM2, ENABLE);

//    /* 启动定时器 */
//    TIM_Cmd(TIM2, ENABLE);
//}


///* 设置电机速度，范围 0~100 */
//static void Motor_SetSpeed(uint8_t speed)
//{
//    if(speed > 100)
//    {
//        speed = 100;
//    }

//    TIM_SetCompare1(
//        TIM2,
//        (PWM_PERIOD + 1) * speed / 100
//    );
//}


///* 电机正转 */
//static void Motor_Forward(uint8_t speed)
//{
//    GPIO_SetBits(GPIOB, MOTOR_STBY_PIN);

//    GPIO_SetBits(GPIOA, MOTOR_IN1_PIN);
//    GPIO_ResetBits(GPIOA, MOTOR_IN2_PIN);

//    Motor_SetSpeed(speed);
//}


///* 电机反转 */
//static void Motor_Reverse(uint8_t speed)
//{
//    GPIO_SetBits(GPIOB, MOTOR_STBY_PIN);

//    GPIO_ResetBits(GPIOA, MOTOR_IN1_PIN);
//    GPIO_SetBits(GPIOA, MOTOR_IN2_PIN);

//    Motor_SetSpeed(speed);
//}


///* 电机停止 */
//static void Motor_Stop(void)
//{
//    Motor_SetSpeed(0);

//    GPIO_ResetBits(GPIOA,
//        MOTOR_IN1_PIN | MOTOR_IN2_PIN);

//    GPIO_ResetBits(GPIOB, MOTOR_STBY_PIN);
//}


///* 主函数 */
//int main(void)
//{
//    /* 初始化延时模块 */
//    Delay_Init();

//    /* 初始化电机驱动 GPIO */
//    Motor_GPIO_Init();

//    /* 初始化 PWM */
//    Motor_PWM_Init();

//    /* 初始停止 */
//    Motor_Stop();

//    while(1)
//    {
//        /* 正转，30% 占空比 */
//        Motor_Forward(30);
//        Delay(1000);

//        /* 停止 */
//        Motor_Stop();
//        Delay(2000);

//        /* 反转，30% 占空比 */
//        Motor_Reverse(30);
//        Delay(1000);

//        /* 停止 */
//        Motor_Stop();
//        Delay(2000);
//    }
//}








//#include "stm32f10x.h"
//#include "usart.h"
//#include "delay.h"

///**
// * USART1 初始化
// * PA9  -> USART1_TX
// * PA10 -> USART1_RX
// * 波特率：115200
// * 格式：8N1
// */
//void USART1_Init(void)
//{
//    GPIO_InitTypeDef GPIO_InitStructure;
//    USART_InitTypeDef USART_InitStructure;

//    /* 1. 开启时钟 */
//    RCC_APB2PeriphClockCmd(
//        RCC_APB2Periph_GPIOA | RCC_APB2Periph_USART1,
//        ENABLE
//    );

//    /* 2. 配置 PA9 为复用推挽输出 */
//    GPIO_InitStructure.GPIO_Pin = GPIO_Pin_9;
//    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
//    GPIO_InitStructure.GPIO_Mode = GPIO_Mode_AF_PP;
//    GPIO_Init(GPIOA, &GPIO_InitStructure);

//    /* 3. 配置 PA10 为浮空输入 */
//    GPIO_InitStructure.GPIO_Pin = GPIO_Pin_10;
//    GPIO_InitStructure.GPIO_Mode = GPIO_Mode_IN_FLOATING;
//    GPIO_Init(GPIOA, &GPIO_InitStructure);

//    /* 4. USART1 参数配置 */
//    USART_InitStructure.USART_BaudRate = 115200;
//    USART_InitStructure.USART_WordLength = USART_WordLength_8b;
//    USART_InitStructure.USART_StopBits = USART_StopBits_1;
//    USART_InitStructure.USART_Parity = USART_Parity_No;
//    USART_InitStructure.USART_HardwareFlowControl =
//        USART_HardwareFlowControl_None;
//    USART_InitStructure.USART_Mode =
//        USART_Mode_Tx | USART_Mode_Rx;

//    USART_Init(USART1, &USART_InitStructure);

//    /* 5. 使能 USART1 */
//    USART_Cmd(USART1, ENABLE);
//}

//int main(void)
//{
//    /* 初始化延迟模块 */
//    Delay_Init();

//    /* 初始化 USART1 */
//    USART1_Init();

//    /* 发送启动信息 */
//    My_USART_SendString(
//        USART1,
//        "STM32 USART1 Start!\r\n"
//    );

//    while (1)
//    {
//        /* 发送 JSON 测试数据 */
//        My_USART_SendString(
//            USART1,
//            "{\"pv_power\":1.25,"
//            "\"wind_power\":0.85,"
//            "\"battery_power\":0.5,"
//            "\"load_power\":1.5,"
//            "\"battery_voltage\":3.92,"
//            "\"battery_current\":0.45,"
//            "\"battery_soc\":78,"
//            "\"light\":520}\r\n"
//        );

//        Delay(1000);
//    }
//}

#include "stm32f10x.h"
#include "stm32f10x_rcc.h"
#include "stm32f10x_gpio.h"
#include "stm32f10x_usart.h"
#include "stm32f10x_i2c.h"

#include "delay.h"
#include "usart.h"
#include "ina226.h"

/*==================== 参数设置 ====================*/

/* INA226 采样电阻 R100 */
#define SHUNT_OHM      0.100f

/*==================== 串口初始化 ====================*/

static void Test_UART_Init(void)
{
    GPIO_InitTypeDef gpio;
    USART_InitTypeDef uart;

    RCC_APB2PeriphClockCmd(
        RCC_APB2Periph_GPIOA |
        RCC_APB2Periph_USART1,
        ENABLE
    );

    /* PA9：TX */
    gpio.GPIO_Pin = GPIO_Pin_9;
    gpio.GPIO_Speed = GPIO_Speed_50MHz;
    gpio.GPIO_Mode = GPIO_Mode_AF_PP;
    GPIO_Init(GPIOA, &gpio);

    /* PA10：RX */
    gpio.GPIO_Pin = GPIO_Pin_10;
    gpio.GPIO_Mode = GPIO_Mode_IN_FLOATING;
    GPIO_Init(GPIOA, &gpio);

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

/*==================== I2C初始化 ====================*/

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

    /* PB6：SCL，PB7：SDA */
    gpio.GPIO_Pin = GPIO_Pin_6 | GPIO_Pin_7;
    gpio.GPIO_Speed = GPIO_Speed_50MHz;
    gpio.GPIO_Mode = GPIO_Mode_AF_OD;

    GPIO_Init(GPIOB, &gpio);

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

/*==================== 数据格式转换 ====================*/

/* 避免使用浮点型printf */
static long micro(float x)
{
    x *= 1000000.0f;

    return (long)(
        x >= 0.0f ?
        x + 0.5f :
        x - 0.5f
    );
}

/*==================== 光伏数据采集 ====================*/

static int Report_PV(void)
{
    INA226_Sample s;

    uint16_t mfr;
    uint16_t die;

    float voltage;
    float power;

    int rc;

    /* 检测INA226 */

    rc = INA226_Identify(
        I2C1,
        INA226_ADDR_DEFAULT,
        &mfr,
        &die
    );

    if (rc != INA226_OK)
    {
        My_USART_Printf(
            USART1,
            "{\"error\":\"ID\",\"code\":%d}\r\n",
            rc
        );

        return rc;
    }

    /* 读取INA226数据 */

    rc = INA226_ReadSample(
        I2C1,
        INA226_ADDR_DEFAULT,
        SHUNT_OHM,
        &s
    );

    if (rc != INA226_OK)
    {
        My_USART_Printf(
            USART1,
            "{\"error\":\"SAMPLE\",\"code\":%d}\r\n",
            rc
        );

        return rc;
    }

    /*
     * VBS连接IN-
     * 光伏电压 = 负载电压 + 分流电阻压降
     */

    voltage = s.bus_V + s.shunt_mV * 0.001f;

    /* 计算光伏输出功率 */

    power = voltage * s.current_A;

    /* JSON格式发送 */

    My_USART_Printf(
        USART1,
        "{\"pv_voltage\":%lde-6,"
        "\"pv_current\":%lde-6,"
        "\"pv_power\":%lde-6,"
        "\"load_v\":%lde-6}\r\n",

        micro(voltage),
        micro(s.current_A),
        micro(power),
        micro(s.bus_V)
    );

    return INA226_OK;
}

/*==================== 主函数 ====================*/

int main(void)
{
    int rc;

    Delay_Init();

    Test_UART_Init();

    Test_I2C_Init();

    Delay(50);

    while (1)
    {
        /* 采集并发送光伏数据 */

        rc = Report_PV();

        /* 每秒采集一次 */

        Delay(1000);

        /* I2C异常恢复 */

        if (rc == INA226_TIMEOUT ||
            rc == INA226_BUS_ERROR)
        {
            Test_I2C_Init();

            Delay(10);
        }
    }
}
