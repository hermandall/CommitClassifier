import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
from app.core.config import settings

class LLMService:
    _instance = None

    def __init__(self):
        self.tokenizer = AutoTokenizer.from_pretrained(settings.MODEL_ID)
        if self.tokenizer.pad_token_id is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
            self.tokenizer.pad_token_id = self.tokenizer.eos_token_id

        self.model = AutoModelForCausalLM.from_pretrained(
            settings.MODEL_ID,
            torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            device_map=settings.DEVICE_MAP,
            low_cpu_mem_usage=True
        )
        
        self.pipe = pipeline(
            "text-generation",
            model=self.model,
            tokenizer=self.tokenizer,
            max_new_tokens=settings.CAT_MAX_NEW_TOKENS,
            return_full_text=False
        )

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def predict(self, prompt: str) -> str:
        """Generate prediction based on prompt."""
        chat = [
            {"role": "system", "content": "You are a software maintenance classifier. Answer with 'Primary: <Type>' and 'Secondary: <Tags>'."},
            {"role": "user", "content": prompt}
        ]
        formatted_prompt = self.tokenizer.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)
        out = self.pipe(formatted_prompt)
        return out[0]["generated_text"]
