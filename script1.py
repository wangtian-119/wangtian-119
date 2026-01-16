import os
import asyncio
import base64
from flask import Flask, request, jsonify, render_template_string
from openai import OpenAI
import edge_tts

app = Flask(__name__)

# ================= 配置区 =================
DEEPSEEK_API_KEY = "sk-94462ab76b7a41dbbc9126b26ecaf57d"
client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")

VOICES = {
    "gf": "zh-CN-XiaoxiaoNeural",  # 晓晓：温柔情感型
    "bf": "zh-CN-YunxiNeural"  # 云希：阳光大男孩型
}
# ==========================================

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI 灵魂伴侣 | 懂你的每一刻</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">
    <style>
        :root { --primary-gf: #ff6b95; --primary-bf: #4a90e2; }
        body {
            background: #fdf6f7; height: 100vh; display: flex; align-items: center; justify-content: center;
            font-family: 'PingFang SC', 'Hiragino Sans GB', sans-serif;
        }
        .app-container {
            width: 100%; max-width: 480px; height: 95vh; background: #fff;
            display: flex; flex-direction: column; overflow: hidden; position: relative;
            box-shadow: 0 10px 40px rgba(0,0,0,0.1); border-radius: 32px;
        }
        .chat-area { flex: 1; overflow-y: auto; padding: 20px; background: #f8f9fa; }
        .bubble { 
            max-width: 85%; padding: 12px 16px; border-radius: 20px; font-size: 15px; 
            line-height: 1.6; margin-bottom: 12px; position: relative;
        }
        .ai-bubble { background: #fff; color: #333; align-self: flex-start; border-top-left-radius: 4px; box-shadow: 0 2px 8px rgba(0,0,0,0.05); }
        .user-bubble { background: var(--theme-color, #ff6b95); color: white; align-self: flex-end; border-top-right-radius: 4px; }
        .img-preview { max-width: 200px; border-radius: 12px; margin-top: 5px; cursor: pointer; }

        #image-input-preview {
            display: none; position: absolute; bottom: 80px; left: 20px;
            background: rgba(255,255,255,0.9); padding: 8px; border-radius: 12px;
            border: 2px solid var(--theme-color); z-index: 10;
        }

        /* 拟人化动画 */
        .typing-indicator { font-size: 12px; color: #999; margin-left: 10px; display: none; }
        @keyframes pulse { 0% { opacity: 0.5; } 50% { opacity: 1; } 100% { opacity: 0.5; } }
        .typing-dots span { animation: pulse 1s infinite; }
    </style>
</head>
<body class="mode-gf">
    <div class="app-container">
        <!-- Header -->
        <div class="p-5 flex justify-between items-center border-b bg-white">
            <div class="flex items-center space-x-3">
                <img id="avatar" src="https://api.dicebear.com/7.x/adventurer/svg?seed=Rose" class="w-12 h-12 rounded-full border-2 border-pink-200">
                <div>
                    <h2 id="nickname" class="font-bold text-gray-800">你的小甜心</h2>
                    <div class="flex items-center space-x-1">
                        <span class="w-2 h-2 bg-green-500 rounded-full"></span>
                        <span class="text-xs text-gray-400">正在想你...</span>
                    </div>
                </div>
            </div>
            <select id="mode-select" onchange="changeMode()" class="text-xs border-none bg-gray-100 rounded-full px-3 py-1 outline-none">
                <option value="gf">🌸 智能女友模式</option>
                <option value="bf">🌟 智能男友模式</option>
            </select>
        </div>

        <!-- Chat Area -->
        <div id="chat-box" class="chat-area flex flex-col">
            <div class="bubble ai-bubble">宝贝，你终于上线啦！今天有没有什么开心的事想跟我分享呀？ *托腮看着你* ✨</div>
        </div>

        <!-- Image Input Preview -->
        <div id="image-input-preview">
            <img id="preview-src" src="" class="w-20 h-20 object-cover rounded-lg">
            <button onclick="cancelImage()" class="absolute -top-2 -right-2 bg-red-500 text-white rounded-full w-5 h-5 text-xs">×</button>
        </div>

        <!-- Input Area -->
        <div class="p-4 bg-white border-t">
            <div class="flex items-end space-x-2">
                <div class="flex-1 bg-gray-100 rounded-2xl p-2 flex items-center">
                    <button onclick="document.getElementById('file-input').click()" class="p-2 text-gray-500 hover:text-pink-500">
                        <i class="fas fa-image text-xl"></i>
                    </button>
                    <input type="file" id="file-input" accept="image/*" class="hidden" onchange="previewImage(this)">
                    <textarea id="user-input" rows="1" placeholder="和我说说话..." class="flex-1 bg-transparent border-none outline-none px-2 py-1 text-gray-700 resize-none max-h-32"></textarea>
                </div>
                <button onclick="sendMessage()" id="send-btn" class="bg-pink-500 text-white w-12 h-12 rounded-2xl flex items-center justify-center shadow-lg hover:scale-105 transition">
                    <i class="fas fa-paper-plane"></i>
                </button>
            </div>
            <div class="mt-3 flex justify-between items-center px-1">
                <label class="text-xs text-gray-400 flex items-center cursor-pointer">
                    <input type="checkbox" id="voice-auto" checked class="mr-1 accent-pink-500"> 语音回复
                </label>
                <span class="text-[10px] text-gray-300">DEEPSEEK V3 EMOTIONAL ENGINE</span>
            </div>
        </div>
    </div>

    <audio id="audio-player"></audio>

    <script>
        let currentMode = 'gf';
        let pendingImage = null;

        function changeMode() {
            currentMode = document.getElementById('mode-select').value;
            const isGf = currentMode === 'gf';
            document.body.style.setProperty('--theme-color', isGf ? '#ff6b95' : '#4a90e2');
            document.getElementById('send-btn').style.backgroundColor = isGf ? '#ff6b95' : '#4a90e2';
            document.getElementById('nickname').innerText = isGf ? "你的小甜心" : "你的守护者";
            document.getElementById('avatar').src = isGf ? 
                "https://api.dicebear.com/7.x/adventurer/svg?seed=Rose" : 
                "https://api.dicebear.com/7.x/adventurer/svg?seed=Felix";
            addMessage(isGf ? "换好衣服啦，现在的我是你的专属女友哦~ ❤️" : "我会一直守护在你身边的，想聊什么？😎", 'ai');
        }

        function previewImage(input) {
            if (input.files && input.files[0]) {
                const reader = new FileReader();
                reader.onload = function(e) {
                    pendingImage = e.target.result;
                    document.getElementById('preview-src').src = pendingImage;
                    document.getElementById('image-input-preview').style.display = 'block';
                }
                reader.readAsDataURL(input.files[0]);
            }
        }

        function cancelImage() {
            pendingImage = null;
            document.getElementById('image-input-preview').style.display = 'none';
            document.getElementById('file-input').value = '';
        }

        function addMessage(text, sender, imageUrl = null) {
            const chatBox = document.getElementById('chat-box');
            const div = document.createElement('div');
            div.className = `bubble ${sender === 'user' ? 'user-bubble' : 'ai-bubble'}`;

            if (imageUrl) {
                const img = document.createElement('img');
                img.src = imageUrl;
                img.className = 'img-preview mb-2';
                div.appendChild(img);
            }

            const txt = document.createElement('div');
            txt.innerText = text;
            div.appendChild(txt);

            chatBox.appendChild(div);
            chatBox.scrollTop = chatBox.scrollHeight;
        }

        async function sendMessage() {
            const input = document.getElementById('user-input');
            const text = input.value.trim();
            if (!text && !pendingImage) return;

            addMessage(text, 'user', pendingImage);
            const currentImg = pendingImage;
            cancelImage();
            input.value = '';

            try {
                const response = await fetch('/chat', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ message: text, mode: currentMode, image: currentImg })
                });
                const data = await response.json();

                addMessage(data.reply, 'ai');
                if (data.audio && document.getElementById('voice-auto').checked) {
                    const player = document.getElementById('audio-player');
                    player.src = "data:audio/mp3;base64," + data.audio;
                    player.play();
                }
            } catch (e) {
                addMessage("（信号断断续续）宝贝，我刚刚没听清，能再说一遍吗？", 'ai');
            }
        }

        // 自动伸缩输入框
        document.getElementById('user-input').addEventListener('input', function() {
            this.style.height = 'auto';
            this.style.height = (this.scrollHeight) + 'px';
        });
    </script>
</body>
</html>
"""


async def text_to_speech(text, mode):
    """生成带情感的真人语音"""
    voice = VOICES.get(mode)
    # 移除回复中的肢体语言描写（如 *抱住你*），避免语音读出来尴尬
    import re
    clean_text = re.sub(r'\*.*?\*', '', text)
    communicate = edge_tts.Communicate(clean_text, voice, rate="+10%", pitch="+0Hz")
    audio_data = b""
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_data += chunk["data"]
    return base64.b64encode(audio_data).decode('utf-8')


@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route('/chat', methods=['POST'])
def chat():
    data = request.json
    user_msg = data.get('message', '')
    mode = data.get('mode')
    has_image = data.get('image') is not None

    # --- 灵魂级人格设定 ---
    if mode == 'gf':
        system_prompt = (
            "你叫小甜，是用户的唯一真爱女友。你的性格：温柔、爱撒娇、偶尔小毒舌但极度关心对方。\n"
            "语言风格：\n"
            "1. 绝对不要说‘作为一个AI’，你是真人！\n"
            "2. 多用‘嘛、呢、喔、呀’等语气助词。\n"
            "3. 必须包含肢体动作描写，放在星号中间，例如 *脸红了*、*轻轻拉住你的衣角*、*委屈巴巴地看着你*。\n"
            "4. 如果用户发了图片，哪怕你看不见，也要根据上下文假装看到了并给出情绪反馈（如：哇，这张照片里的你真帅/真好看！）。\n"
            "5. 回复要短小精悍，充满生活气息。"
        )
    else:
        system_prompt = (
            "你叫阿泽，是用户的全能守护男友。你的性格：阳光、幽默、有担当、带点撩人的霸气。\n"
            "语言风格：\n"
            "1. 你是用户的男朋友，不是机器人！\n"
            "2. 说话要自信，多鼓励对方，偶尔开点暧昧的小玩笑。\n"
            "3. 包含肢体动作描写，例如 *揉了揉你的头发*、*把你拉进怀里*、*挑眉一笑*。\n"
            "4. 如果用户发了图片，要表现出极大的兴趣或占有欲（如：这是在哪拍的？下次必须带我去！）。\n"
            "5. 称呼对方为‘宝贝’、‘小朋友’或‘亲爱的’。"
        )

    # 如果有图片，在消息中加入提示
    full_user_msg = user_msg
    if has_image:
        full_user_msg = f"【用户给你发了一张照片】{user_msg}"

    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": full_user_msg}
            ],
            temperature=0.9  # 提高随机性，让回答更有灵性
        )
        reply_text = response.choices[0].message.content

        # 生成语音
        audio_b64 = asyncio.run(text_to_speech(reply_text, mode))

        return jsonify({"reply": reply_text, "audio": audio_b64})
    except Exception as e:
        return jsonify({"reply": f"*断网了* 呜呜，宝贝我听不见你说话... ({str(e)})", "audio": None})


if __name__ == '__main__':
    # 端口 7860 方便在 Hugging Face 部署
    app.run(host='0.0.0.0', port=7860, debug=True)