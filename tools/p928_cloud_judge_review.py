import json, time, urllib.request, urllib.error, os

BASE = "/home/user/Doubao/chats/38439031943973378/p928"
CFG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/cloud_model/config.json"
cfg = json.load(open(CFG))
base = cfg["base_url"].rstrip("/")
key = cfg["api_key"]
model = cfg["model"]
url = base + "/chat/completions"

material = open(os.path.join(BASE, "judge_material.md"), encoding="utf-8").read()

questions = """请你作为独立的研究方法裁判，只依据上面材料里给的读数下判断，不要假设材料外的信息；不使用褒义/价值判断词，只给结论、依据、可执行动作。回答分四个问题：

Q1 证据质量分层：874–927 这四十余层普查，哪些读数可以作为「开跑 300 样本前的可行性判断」，哪些必须降级为「现象分层、不能当证据」？明确指出小样本（20 题、nB=4/11）、同题多点不独立、同批样本内指标过拟合、落盘摘要量而非 raw logits 这四类盲区各自削弱了哪类结论。

Q2 标注可靠性是否阻断开跑：规则标注 recall=0.0、四道真错题全漏标、对题反报警。按判决设计「正则匹配分步结果标首个错误步」的口径，这层硬伤是否已经构成开跑 300 样本的阻断项？先修标注还是先采信号？给出在 8GB/CPU、本地 7B 条件下能落地的标注核查步骤（用哪些现有文件、核什么、什么算通过）。

Q3 共线对应的是哪一层：三线索强共线（ent↔top1_p MI=1.0/phi=−1.0，首 PC 0.85，题内有效维度≈1–2），线索-标签 MI 全部 <0.03bit。这是否正好印证判决机制2（硬二值化 + 特征共线，有效维度<2）？请区分：这是「特征实现层把本可独立的信号做成了共线」，还是「信号源层本就只有一个全局累积错误标量」？现有三线索与判决设计的 6 位特征（全局不确定/计算风险/逻辑风险/稳定/事实风险/跳步风险）是什么关系——我们观察到的共线，哪些是可以通过换特征定义解开的，哪些是机制1（注意力弥散、无步骤级特异性）造成的、换特征也解不开？

Q4 下一步最小顺序与退路判据：在现有硬件约束下，给出先做什么、后做什么的最小可执行顺序；每一步的通过/不通过判据是什么；在哪一步、看到什么读数形状，就触发退路（放弃不确定性符号编码，转步骤级注意力流分支）。不要把 300 样本全量开跑作为第一步。

输出要求：每个问题先给一句话判决，再列依据（引用材料里的具体数字），最后列可执行动作；若材料不足以判断，明确说哪条信息缺、要补什么。"""

system = "你是严格的研究方法裁判，擅长识别小样本假象、共线冗余、过拟合指标和机制性失败。回答中文，结构化，克制。"

body = {
    "model": model,
    "messages": [
        {"role": "system", "content": system},
        {"role": "user", "content": material + "\n\n" + questions},
    ],
    "stream": True,
    "max_tokens": 32000,
    "temperature": 0.2,
}

headers = {"Content-Type": "application/json", "Authorization": "Bearer " + key}
data = json.dumps(body).encode("utf-8")
req = urllib.request.Request(url, data=data, headers=headers, method="POST")

t0 = time.time()
content, reasoning = [], []
status = None
err = None
try:
    with urllib.request.urlopen(req, timeout=600) as resp:
        status = resp.status
        for raw in resp:
            line = raw.decode("utf-8", "ignore").strip()
            if not line or not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            try:
                obj = json.loads(payload)
            except Exception:
                continue
            ch = obj.get("choices", [{}])[0]
            delta = ch.get("delta", {})
            if delta.get("content"):
                content.append(delta["content"])
            if delta.get("reasoning_content"):
                reasoning.append(delta["reasoning_content"])
            # 末块 usage 可能为空，忽略
except urllib.error.HTTPError as e:
    err = f"HTTPError {e.code}: {e.read()[:300]!r}"
except Exception as e:
    err = f"{type(e).__name__}: {e}"

dt = time.time() - t0
out = {
    "status": status,
    "elapsed_s": round(dt, 1),
    "error": err,
    "content_chars": len("".join(content)),
    "reasoning_chars": len("".join(reasoning)),
    "content": "".join(content),
    "reasoning": "".join(reasoning),
}
json.dump(out, open(os.path.join(BASE, "judge_reply.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("status", status, "elapsed", dt, "content", out["content_chars"], "reasoning", out["reasoning_chars"], "err", err)
