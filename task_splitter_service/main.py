
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any
from config import settings
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
import aiohttp
import asyncio
from openai import AsyncOpenAI

app = FastAPI(
    title="Split Service",
    description="",
    version="1.0.0"
)


class TaskData(BaseModel):
    task_id: int
    name: str
    description: str
    user_id: int
    created_at: str

class AISubtask(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=10)
    deadline_offset_days: int = Field(..., ge=1, le=30)

class AIResponse(BaseModel):
    task_name: str
    strategy: str
    subtasks: List[AISubtask]

class SubtaskResponse(BaseModel):
    name: str
    description: str
    deadline: str  # ISO формат

class SplitResponse(BaseModel):
    subtasks: List[SubtaskResponse]
    strategy: str
    source: str

    
client = AsyncOpenAI(
  base_url="https://openrouter.ai/api/v1",
  api_key=settings.api_ai_key
)
async def generateSch(task_name, task_description):
    prompt = f"""
Ты - эксперт по управлению проектами и декомпозиции задач. Твоя задача - разбить задачу на подзадачи.

ПРАВИЛА:
1. Разбей задачу на 3-4 подзадач
2. Каждая подзадача должна быть конкретной, измеримой и выполнимой
3. Подзадачи должны идти в логическом порядке выполнения
4. Для каждой подзадачи укажи:
   - name: краткое название (максимум 5-7 слов)
   - description: подробное описание что нужно сделать (3-5 предложений)
   - deadline_offset_days: через сколько дней от сегодняшнего дня должен быть дедлайн (число от 1 до 30)

ФОРМАТ ОТВЕТА (ТОЛЬКО JSON):
{{
  "task_name": "Исходное название задачи",
  "strategy": "краткое описание стратегии разбивки",
  "subtasks": [
    {{
      "name": "Название подзадачи 1",
      "description": "Подробное описание подзадачи 1",
      "deadline_offset_days": 3
    }},
    {{
      "name": "Название подзадачи 2",
      "description": "Подробное описание подзадачи 2",
      "deadline_offset_days": 7
    }}
  ]
}}

ВАЖНО:
 - deadline_offset_days должно быть числом, указывающим через сколько дней от сегодняшнего дня должен быть дедлайн
 - Первая подзадача должна иметь deadline_offset_days от 1 до 5 дней
 - Последняя подзадача не должна превышать 30 дней
 - deadline_offset_days должны увеличиваться с каждой подзадачей
 - Общая длительность не должна превышать 30 дней

ЗАДАЧА ДЛЯ РАЗБИВКИ:
Название: {task_name}
Описание: {task_description}
Ты должен разбить именно ЭТУ задачу на подзадачи. Не надо придумывать свои задачи.

Начни ответ сразу с JSON, без пояснений.
"""
#     return """
# {
#   "task_name": "Исходное название задачи",
#   "strategy": "краткое описание стратегии разбивки",
#   "subtasks": [
#     {
#       "name": "Название подзадачи 1",
#       "description": "Подробное описание подзадачи 1",
#       "deadline_offset_days": 3
#     },
#     {
#       "name": "Название подзадачи 2",
#       "description": "Подробное описание подзадачи 2",
#       "deadline_offset_days": 7
#     }
#   ]
# }
#     """
    try:
        completion = await client.chat.completions.create(
            model="tngtech/deepseek-r1t2-chimera:free",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            max_tokens=1000,
            temperature=0.7
        )
        print(completion.choices[0].message.content)
        return completion.choices[0].message.content
    
    except Exception as e:
        raise

    # completion = client.chat.completions.create(
    #     model="tngtech/deepseek-r1t2-chimera:free",
    #     messages=[
    #         {
    #         "role": "user",
    #         "content": prompt
    #         }
    #     ]
    # )
    
    # return completion.choices[0].message.content




class AISubtask(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=10)
    deadline_offset_days: int = Field(..., ge=1, le=30)

class AIResponse(BaseModel):
    task_name: str
    strategy: str
    subtasks: List[AISubtask]


def convert_ai_response_to_subtasks(ai_response: AIResponse) -> List[dict]:
    base_date = datetime.now()
    subtasks = []
    
    for ai_subtask in ai_response.subtasks:
        deadline = base_date + timedelta(days=ai_subtask.deadline_offset_days)
        subtask = {
            "name": ai_subtask.name,
            "description": ai_subtask.description,
            "deadline": deadline.isoformat()
        }
        subtasks.append(subtask)
    return subtasks

async def call_ai_for_splitting(task_name: str, task_description: str) -> Dict[str, Any]:
    content = await generateSch(task_name, task_description)
    if content.startswith("```json"):
        content = content[7:-3]
    elif content.startswith("```"):
        content = content[3:-3]

    ai_data = json.loads(content)
    
    ai_response = AIResponse(**ai_data)
    subtasks = convert_ai_response_to_subtasks(ai_response)
    
    return {
        "subtasks": subtasks,
        "strategy": ai_response.strategy,
        "source": "ai"
    }
    


async def split_with_ai(task_data: TaskData) -> SplitResponse:    
    print("hellO")
    result = await call_ai_for_splitting(
        task_name=task_data.name,
        task_description=task_data.description
    )
    return result


@app.post("/split", response_model=SplitResponse)
async def split_task(task_data: TaskData):
    try:
        result = await split_with_ai(task_data)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Внутренняя ошибка сервера: {str(e)}")


if __name__ == "__main__":
    import uvicorn

    
    uvicorn.run(
          "main:app",
        host="0.0.0.0",
        port=settings.port,
        reload=False,
        log_level="info"
    )

# import asyncio
    
# async def main():
#     result = await call_ai_for_splitting("Написать приложение IOS", "Я хочу написать простое приложение IOS")
#     print(result)


# asyncio.run(main())