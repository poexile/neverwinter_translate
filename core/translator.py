"""Ollama API 번역기"""

import requests
from utils.constants import DEFAULT_SYSTEM_PROMPT

class OllamaTranslator:
    """Ollama API 를 사용한 번역 클래스"""
    
    def __init__(self, model: str = "", 
                 host: str = "http://localhost:11434", 
                 system_prompt: str = ""):
        self.model = model
        self.host = host
        self.system_prompt = system_prompt
    
    @staticmethod
    def get_available_models(host: str = "http://localhost:11434") -> list:
        """사용 가능한 모델 목록 가져오기"""
        try:
            response = requests.get(f"{host}/api/tags", timeout=10)
            if response.status_code == 200:
                models = response.json().get("models", [])
                return [m.get("name", "") for m in models]
        except Exception as e:
            print(f"모델 목록 조회 오류: {e}")
        return []
    
    def translate(self, text: str, src_lang: str = "English", 
                tgt_lang: str = "Korean", max_retries: int = 3) -> str:
        """텍스트 번역 (단일) - 재시도 포함"""
        default_prompt = DEFAULT_SYSTEM_PROMPT
        system_prompt = self.system_prompt.strip() if self.system_prompt.strip() else default_prompt
        
        if "{text}" not in system_prompt:
            system_prompt = system_prompt.rstrip() + "\n\n{text}"
        
        final_prompt = system_prompt.replace("{text}", text)
        
        # 🔧 재시도 로프
        for attempt in range(max_retries):
            try:
                response = requests.post(
                    f"{self.host}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": final_prompt,
                        "stream": False,
                        "options": {
                            "temperature": 0.1,
                            "top_p": 0.9
                        }
                    },
                    timeout=120  # 2 분
                )
                if response.status_code == 200:
                    result = response.json().get("response", "").strip()
                    if result:  # 빈 결과 아니면 성공
                        return result
            except requests.exceptions.Timeout:
                print(f"⚠️ 타임아웃 (시도 {attempt + 1}/{max_retries}): {text[:50]}...")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)  # 지수 백오프 (2 초, 4 초, 8 초...)
            except Exception as e:
                print(f"번역 오류: {e}")
                if attempt < max_retries - 1:
                    time.sleep(1)
        
        return ""  # 모든 시도 실패