"""Fine-tunes Qwen3.5 into Droplet's assistant with LoRA (Unsloth).

Where to run it
  Lab PC:  python training/finetune_slm.py --size 2b     (then --size 4b the next day)
  Kaggle:  new notebook, GPU T4 x2, Internet on. Upload train.jsonl and val.jsonl as a
           dataset, paste this file into one cell, set SIZE and DATA_DIR below, run it.

In:   training/data/train.jsonl and val.jsonl (written by slm_data.py build)
Out:  training/out/slm-<size>/lora/   the adapter (small, keep a copy off the PC)
      training/out/slm-<size>/gguf/   a 4-bit .gguf file for Ollama or llama.cpp
About 45 minutes for 2B and 1.5 hours for 4B on a 16 GB card.
"""

import argparse
import sys
from pathlib import Path

# Settings: change these, not the code below.
SIZE = "2b"  # "2b" or "4b"
DATA_DIR = Path(__file__).resolve().parent / "data" if "__file__" in globals() else Path("/kaggle/input/droplet-slm")
OUT_DIR = Path(__file__).resolve().parent / "out" if "__file__" in globals() else Path("/kaggle/working")
MAX_SEQ_LEN = 2048
EPOCHS = 2
LEARNING_RATE = 2e-4

if "ipykernel" not in sys.modules:  # run as a script: read --size
    parser = argparse.ArgumentParser()
    parser.add_argument("--size", choices=["2b", "4b"], default=SIZE)
    parser.add_argument("--epochs", type=int, default=EPOCHS)
    args = parser.parse_args()
    SIZE, EPOCHS = args.size, args.epochs

BASE_MODEL = {"2b": "unsloth/Qwen3.5-2B", "4b": "unsloth/Qwen3.5-4B"}[SIZE]
OUT = OUT_DIR / f"slm-{SIZE}"

# 1. Load the base model in 16-bit and add LoRA (Unsloth advises against 4-bit for Qwen3.5).
from unsloth import FastLanguageModel  # noqa: E402  (Unsloth must be imported first)

model, tokenizer = FastLanguageModel.from_pretrained(
    model_name=BASE_MODEL, max_seq_length=MAX_SEQ_LEN, load_in_4bit=False, load_in_16bit=True
)
model = FastLanguageModel.get_peft_model(
    model,
    r=16,
    lora_alpha=16,
    lora_dropout=0,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    use_gradient_checkpointing="unsloth",
    random_state=3407,
)
text_tokenizer = getattr(tokenizer, "tokenizer", tokenizer)  # Qwen3.5 may load a processor

# 2. Each chat becomes one string in the model's own chat template, with thinking off,
#    the same way Ollama will prompt it.
from datasets import load_dataset  # noqa: E402

data = load_dataset("json", data_files={"train": str(DATA_DIR / "train.jsonl"), "val": str(DATA_DIR / "val.jsonl")})


def to_text(batch):
    return {
        "text": [
            text_tokenizer.apply_chat_template(msgs, tokenize=False, enable_thinking=False)
            for msgs in batch["messages"]
        ]
    }


data = data.map(to_text, batched=True, remove_columns=data["train"].column_names)
print(data["train"][0]["text"][-600:])  # CHECK: ends with the assistant's answer, no <think> text

# 3. Train on the answers only (the system message and question are masked out).
from trl import SFTConfig, SFTTrainer  # noqa: E402
from unsloth.chat_templates import train_on_responses_only  # noqa: E402

trainer = SFTTrainer(
    model=model,
    tokenizer=text_tokenizer,
    train_dataset=data["train"],
    eval_dataset=data["val"],
    args=SFTConfig(
        dataset_text_field="text",
        max_seq_length=MAX_SEQ_LEN,
        per_device_train_batch_size=2,
        gradient_accumulation_steps=4,
        num_train_epochs=EPOCHS,
        learning_rate=LEARNING_RATE,
        warmup_steps=10,
        lr_scheduler_type="linear",
        optim="adamw_8bit",
        logging_steps=10,
        eval_strategy="epoch",
        save_strategy="no",
        output_dir=str(OUT / "checkpoints"),
        seed=3407,
        report_to="none",
    ),
)
trainer = train_on_responses_only(
    trainer, instruction_part="<|im_start|>user\n", response_part="<|im_start|>assistant\n"
)
print(trainer.train())
# eval_loss is printed after each epoch. If it goes UP in epoch 2, train again with --epochs 1.

# 4. One question it hasn't seen, as a quick look.
FastLanguageModel.for_inference(model)
sample = load_dataset("json", data_files=str(DATA_DIR / "val.jsonl"))["train"][0]["messages"][:-1]
prompt = text_tokenizer.apply_chat_template(sample, tokenize=False, add_generation_prompt=True, enable_thinking=False)
inputs = text_tokenizer(prompt, return_tensors="pt").to("cuda")
reply = model.generate(**inputs, max_new_tokens=250, temperature=0.3, do_sample=True)
print("Q:", sample[-1]["content"])
print("A:", text_tokenizer.decode(reply[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True))

# 5. Save the adapter, then a 4-bit GGUF for Ollama / llama.cpp.
model.save_pretrained(str(OUT / "lora"))
text_tokenizer.save_pretrained(str(OUT / "lora"))
model.save_pretrained_gguf(str(OUT / "gguf"), text_tokenizer, quantization_method="q4_k_m")
print(f"Saved to {OUT}. Copy the whole folder off this PC.")