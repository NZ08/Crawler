"""
Qwen模型微调示例 - 使用LoRA进行高效微调
这是一个教学用的简单示例，帮助理解LLM微调的基本流程
"""

import os
from datasets import load_dataset
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments, Trainer
from peft import LoraConfig, get_peft_model, TaskType
import torch

# 配置参数
MODEL_NAME = "Qwen/Qwen2-0.5B"  # 使用较小的模型便于学习
OUTPUT_DIR = "./qwen_finetune_demo"
EPOCHS = 3
BATCH_SIZE = 2
LEARNING_RATE = 3e-4

def load_model_and_tokenizer():
    """加载预训练模型和分词器"""
    print(f"正在加载模型: {MODEL_NAME}")
    
    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_NAME,
        trust_remote_code=True
    )
    
    # Qwen模型需要设置padding token
    tokenizer.pad_token = tokenizer.eos_token
    
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_NAME,
        device_map="auto",
        torch_dtype=torch.float16,
        trust_remote_code=True
    )
    
    print(f"模型加载完成，参数量: {model.num_parameters() / 1e6:.2f}M")
    return model, tokenizer

def prepare_dataset(tokenizer):
    """
    准备训练数据集
    这里使用简单的对话格式示例
    """
    # 示例数据集 - 实际使用时替换为你的数据
    data = [
        {"instruction": "解释什么是机器学习", "output": "机器学习是人工智能的一个分支..."},
        {"instruction": "如何学习Python", "output": "学习Python可以..."},
        {"instruction": "什么是深度学习", "output": "深度学习是机器学习的..."},
    ]
    
    def format_example(example):
        """将数据格式化为模型需要的格式"""
        prompt = f"指令: {example['instruction']}\n回答: {example['output']}"
        return {"text": prompt}
    
    # 实际项目中使用 load_dataset 加载你的数据
    # dataset = load_dataset("your_dataset_path")
    
    # 这里简化处理，返回格式化后的文本
    formatted_data = [format_example(d) for d in data]
    return formatted_data

def tokenize_function(examples, tokenizer, max_length=512):
    """对文本进行分词"""
    tokenized = tokenizer(
        examples["text"],
        truncation=True,
        max_length=max_length,
        padding="max_length",
        return_tensors=None
    )
    tokenized["labels"] = tokenized["input_ids"].copy()
    return tokenized

def setup_lora(model):
    """
    配置LoRA微调
    LoRA是一种高效的微调方法，只更新少量参数
    """
    lora_config = LoraConfig(
        task_type=TaskType.CAUSAL_LM,  # 因果语言模型任务
        r=8,                             # LoRA rank维度
        lora_alpha=16,                  # LoRA alpha参数
        lora_dropout=0.05,              # Dropout率
        target_modules=["q_proj", "v_proj"],  # 应用LoRA的模块
        bias="none",
        inference_mode=False
    )
    
    # 将LoRA应用到模型
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()
    
    return model

def train_model(model, tokenizer):
    """
    训练模型
    """
    # 准备数据
    raw_data = prepare_dataset(tokenizer)
    
    # 转换为datasets格式（简化版本）
    from datasets import Dataset
    dataset = Dataset.from_dict({
        "text": [d["text"] for d in raw_data]
    })
    
    # 分词
    dataset = dataset.map(
        lambda x: tokenize_function(x, tokenizer),
        batched=False,
        remove_columns=["text"]
    )
    
    # 训练配置
    training_args = TrainingArguments(
        output_dir=OUTPUT_DIR,
        num_train_epochs=EPOCHS,
        per_device_train_batch_size=BATCH_SIZE,
        learning_rate=LEARNING_RATE,
        logging_steps=10,
        save_steps=100,
        save_total_limit=2,
        fp16=True,
        report_to="none",
        gradient_accumulation_steps=4,
        warmup_steps=10,
    )
    
    # 创建Trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=dataset,
        tokenizer=tokenizer,
    )
    
    # 开始训练
    print("\n开始训练...")
    trainer.train()
    
    # 保存模型
    model.save_pretrained(f"{OUTPUT_DIR}/final_model")
    print(f"\n模型已保存到: {OUTPUT_DIR}/final_model")

def inference_demo(model, tokenizer):
    """
    推理演示
    """
    print("\n" + "="*50)
    print("推理演示")
    print("="*50)
    
    model.eval()
    
    prompt = "指令: 什么是Python\n回答:"
    
    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
    
    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=100,
            temperature=0.7,
            do_sample=True
        )
    
    response = tokenizer.decode(outputs[0], skip_special_tokens=True)
    print(f"\n输入: {prompt}")
    print(f"输出: {response}")

def main():
    """主函数"""
    print("Qwen模型微调示例")
    print("="*50)
    
    # 1. 加载模型和分词器
    model, tokenizer = load_model_and_tokenizer()
    
    # 2. 应用LoRA
    model = setup_lora(model)
    
    # 3. 训练模型
    train_model(model, tokenizer)
    
    # 4. 推理演示
    inference_demo(model, tokenizer)

if __name__ == "__main__":
    main()
