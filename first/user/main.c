
#include "stm32f10x.h"
#include "delay.h"

/* TB6612FNG 引脚定义 */
#define MOTOR_PWM_PIN       GPIO_Pin_0    // PA0
#define MOTOR_IN1_PIN       GPIO_Pin_1    // PA1
#define MOTOR_IN2_PIN       GPIO_Pin_2    // PA2
#define MOTOR_STBY_PIN      GPIO_Pin_0    // PB0

/* PWM 参数 */
#define PWM_PERIOD          999

/* 函数声明 */
static void Motor_GPIO_Init(void);
static void Motor_PWM_Init(void);
static void Motor_SetSpeed(uint8_t speed);
static void Motor_Forward(uint8_t speed);
static void Motor_Reverse(uint8_t speed);
static void Motor_Stop(void);


/* GPIO 初始化 */
static void Motor_GPIO_Init(void)
{
    GPIO_InitTypeDef GPIO_InitStructure;

    /* 开启 GPIOA、GPIOB 时钟 */
    RCC_APB2PeriphClockCmd(
        RCC_APB2Periph_GPIOA |
        RCC_APB2Periph_GPIOB,
        ENABLE
    );

    /* PA0：PWM 输出 */
    GPIO_InitStructure.GPIO_Pin = MOTOR_PWM_PIN;
    GPIO_InitStructure.GPIO_Mode = GPIO_Mode_AF_PP;
    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
    GPIO_Init(GPIOA, &GPIO_InitStructure);

    /* PA1、PA2：方向控制 */
    GPIO_InitStructure.GPIO_Pin =
        MOTOR_IN1_PIN | MOTOR_IN2_PIN;
    GPIO_InitStructure.GPIO_Mode = GPIO_Mode_Out_PP;
    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
    GPIO_Init(GPIOA, &GPIO_InitStructure);

    /* PB0：STBY 使能控制 */
    GPIO_InitStructure.GPIO_Pin = MOTOR_STBY_PIN;
    GPIO_InitStructure.GPIO_Mode = GPIO_Mode_Out_PP;
    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
    GPIO_Init(GPIOB, &GPIO_InitStructure);

    /* 初始化时关闭驱动 */
    GPIO_ResetBits(GPIOB, MOTOR_STBY_PIN);

    GPIO_ResetBits(GPIOA,
        MOTOR_IN1_PIN | MOTOR_IN2_PIN);
}


/* TIM2_CH1 PWM 初始化，输出引脚 PA0 */
static void Motor_PWM_Init(void)
{
    TIM_TimeBaseInitTypeDef TIM_TimeBaseStructure;
    TIM_OCInitTypeDef TIM_OCInitStructure;

    /* 开启 TIM2 时钟 */
    RCC_APB1PeriphClockCmd(RCC_APB1Periph_TIM2, ENABLE);

    /* 定时器基础配置 */
    TIM_TimeBaseStructure.TIM_Period = PWM_PERIOD;
    TIM_TimeBaseStructure.TIM_Prescaler = 71;
    TIM_TimeBaseStructure.TIM_ClockDivision =
        TIM_CKD_DIV1;
    TIM_TimeBaseStructure.TIM_CounterMode =
        TIM_CounterMode_Up;

    TIM_TimeBaseInit(TIM2, &TIM_TimeBaseStructure);

    /* PWM 模式配置 */
    TIM_OCStructInit(&TIM_OCInitStructure);

    TIM_OCInitStructure.TIM_OCMode =
        TIM_OCMode_PWM1;

    TIM_OCInitStructure.TIM_OutputState =
        TIM_OutputState_Enable;

    TIM_OCInitStructure.TIM_Pulse = 0;

    TIM_OCInitStructure.TIM_OCPolarity =
        TIM_OCPolarity_High;

    TIM_OC1Init(TIM2, &TIM_OCInitStructure);

    /* 使能预装载 */
    TIM_OC1PreloadConfig(
        TIM2,
        TIM_OCPreload_Enable
    );

    TIM_ARRPreloadConfig(TIM2, ENABLE);

    /* 启动定时器 */
    TIM_Cmd(TIM2, ENABLE);
}


/* 设置电机速度，范围 0~100 */
static void Motor_SetSpeed(uint8_t speed)
{
    if(speed > 100)
    {
        speed = 100;
    }

    TIM_SetCompare1(
        TIM2,
        (PWM_PERIOD + 1) * speed / 100
    );
}


/* 电机正转 */
static void Motor_Forward(uint8_t speed)
{
    GPIO_SetBits(GPIOB, MOTOR_STBY_PIN);

    GPIO_SetBits(GPIOA, MOTOR_IN1_PIN);
    GPIO_ResetBits(GPIOA, MOTOR_IN2_PIN);

    Motor_SetSpeed(speed);
}


/* 电机反转 */
static void Motor_Reverse(uint8_t speed)
{
    GPIO_SetBits(GPIOB, MOTOR_STBY_PIN);

    GPIO_ResetBits(GPIOA, MOTOR_IN1_PIN);
    GPIO_SetBits(GPIOA, MOTOR_IN2_PIN);

    Motor_SetSpeed(speed);
}


/* 电机停止 */
static void Motor_Stop(void)
{
    Motor_SetSpeed(0);

    GPIO_ResetBits(GPIOA,
        MOTOR_IN1_PIN | MOTOR_IN2_PIN);

    GPIO_ResetBits(GPIOB, MOTOR_STBY_PIN);
}


/* 主函数 */
int main(void)
{
    /* 初始化延时模块 */
    Delay_Init();

    /* 初始化电机驱动 GPIO */
    Motor_GPIO_Init();

    /* 初始化 PWM */
    Motor_PWM_Init();

    /* 初始停止 */
    Motor_Stop();

    while(1)
    {
        /* 正转，30% 占空比 */
        Motor_Forward(30);
        Delay(1000);

        /* 停止 */
        Motor_Stop();
        Delay(2000);

        /* 反转，30% 占空比 */
        Motor_Reverse(30);
        Delay(1000);

        /* 停止 */
        Motor_Stop();
        Delay(2000);
    }
}
