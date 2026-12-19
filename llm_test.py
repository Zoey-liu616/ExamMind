from accounts import ai_key,model_name

def generate_answer(prompt):
    key=ai_key()
    if not key:raise ValueError("该账号尚未配置 AI 服务。请在侧栏「AI 设置」中配置，或使用本地练习。")
    try:
        from openai import OpenAI
    except ImportError:
        raise ValueError("当前环境缺少 openai 依赖，请安装 requirements.txt 中的依赖。") from None
    try:
        with OpenAI(api_key=key,base_url="https://api.deepseek.com",timeout=100,max_retries=0) as client:
            response=client.chat.completions.create(model=model_name(),messages=[{"role":"user","content":prompt}],stream=False)
            text=response.choices[0].message.content
            if text and text.strip():return text
    except Exception as exc:
        reason={400:"请求格式不符合模型要求，请检查模型名称或缩小出题范围。",401:"密钥未通过验证，请在 AI 设置中重新配置。",402:"DeepSeek 余额不足。",403:"当前密钥没有访问权限。",404:"找不到该模型，请检查模型名。",429:"请求过于频繁，请稍后重试。"}
        raise ValueError(reason.get(getattr(exc,"status_code",None),"暂时无法连接 DeepSeek，请检查网络或稍后重试。")) from None
    raise ValueError("模型没有返回有效文字，请重试。")
