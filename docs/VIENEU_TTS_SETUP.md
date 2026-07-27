# Cài và dùng VieNeu-TTS trong OpenMontage

VieNeu-TTS là provider TTS cục bộ cho tiếng Việt. Tích hợp này dùng giọng preset của VieNeu-TTS v3 Turbo, phát ra WAV 48 kHz và không cần API key. Lần chạy đầu tiên vẫn cần Internet để SDK tải model về cache cục bộ.

## Điều kiện và lựa chọn đã dùng

- OpenMontage đang chạy Python 3.14, trong khi VieNeu-TTS cần stack ONNX riêng. Vì vậy provider dùng môi trường `.venv-vieneu` độc lập với Python 3.12; không thay đổi `.venv` của dự án.
- Bản CPU/ONNX là mặc định: phù hợp nhất khi chưa phát hiện NVIDIA GPU. Voice cloning không được bật trong setup CPU này.
- VieNeu v3 Turbo đang cài trong dự án dùng `sea-g2p` đi kèm SDK để phonemize; không cần eSpeak NG cho CPU/ONNX provider này.

## 1. eSpeak NG: không cần cho provider v3 này

Tài liệu cài đặt generic của VieNeu vẫn liệt kê eSpeak NG. Tuy nhiên package VieNeu 3.2.3 thực tế được cài trong OpenMontage dùng `sea-g2p` và sample đã render thành công mà không gọi eSpeak. Vì vậy không cần cài eSpeak toàn máy hoặc quyền Administrator cho setup CPU/ONNX này.

## 2. Tạo môi trường VieNeu tách biệt

Chạy tại thư mục gốc OpenMontage. Các lệnh này không thay đổi dependency của `.venv` dự án.

```powershell
python -m pip install --upgrade uv
python -m uv python install 3.12
python -m uv venv .venv-vieneu --python 3.12
python -m uv pip install --python .\.venv-vieneu\Scripts\python.exe vieneu
```

## 3. Xác nhận SDK và tải model local một lần

Lệnh bên dưới tải model vào Hugging Face cache trong lần đầu và tạo sample WAV. Những lần sau không cần mạng nếu cache còn nguyên.

```powershell
@'
from vieneu import Vieneu

with Vieneu(backend="onnx", precision="int8") as tts:
    audio = tts.infer(
        "Xin chào. Đây là giọng đọc tiếng Việt từ VieNeu-TTS.",
        style="tu_nhien",
    )
    tts.save(audio, "projects\\vieneu-sample.wav")
'@ | .\.venv-vieneu\Scripts\python.exe
```

## 4. Dùng provider trong OpenMontage

Provider `vieneu_tts` sẽ tự được `tools.tool_registry` phát hiện. Kiểm tra trạng thái:

```powershell
python -c "from tools.tool_registry import registry; registry.discover(); print(next(t.get_info() for t in registry.get_by_capability('tts') if t.name == 'vieneu_tts'))"
```

Tạo sample bằng provider:

```powershell
@'
from tools.audio.vieneu_tts import VieNeuTTS

result = VieNeuTTS().execute({
    "text": "Giấc mơ có thể là cách não bộ sắp xếp ký ức và cảm xúc khi chúng ta ngủ.",
    "style": "tu_nhien",
    "precision": "int8",
    "output_path": "projects/vieneu-sample.wav",
})
print(result.success, result.data if result.success else result.error)
'@ | python
```

Để selector luôn dùng VieNeu:

```python
from tools.audio.tts_selector import TTSSelector

result = TTSSelector().execute({
    "preferred_provider": "vieneu",
    "voice_id": "Phạm Tuyên",
    "text": "Nội dung narration tiếng Việt.",
    "output_path": "projects/my-video/assets/audio/narration.wav",
})
```

## Giọng và phong cách

Liệt kê tên các giọng preset đã có:

```powershell
@'
from tools.audio.vieneu_tts import VieNeuTTS
result = VieNeuTTS().list_voices()
print(result.data if result.success else result.error)
'@ | python
```

Các phong cách hỗ trợ là `tu_nhien`, `tin_tuc`, và `doc_truyen`. Hãy tạo sample ngắn, nghe và duyệt giọng/pacing trước khi sinh narration đầy đủ.

Giọng mặc định là `Phạm Tuyên`. Khi cần chọn tên giọng có dấu, hãy lưu đoạn Python gọi `TTSSelector` hoặc `VieNeuTTS` thành file UTF-8 rồi chạy file đó; cách này tránh PowerShell pipe dùng code page cũ làm hỏng dấu tiếng Việt.

## Xử lý lỗi thường gặp

- `VieNeu-TTS is not available`: kiểm tra `.venv-vieneu\\Scripts\\python.exe` tồn tại, rồi chạy lại bước 2.
- Lỗi phonemizer: chạy lại lệnh cài `vieneu` trong bước 2 để khôi phục `sea-g2p` đi kèm SDK.
- Lần đầu chậm hoặc lỗi mạng: SDK đang tải model; thử lại khi có mạng. Sau khi cache hoàn tất, render local/offline.
- Thiếu RAM: dùng `precision="int8"` và đóng các ứng dụng nặng trước khi render.

## Nguồn chính thức

- [VieNeu-TTS installation](https://docs.vieneu.io/docs/getting-started/installation/)
- [VieNeu-TTS SDK overview](https://docs.vieneu.io/docs/sdk/overview/)
- [VieNeu-TTS GitHub](https://github.com/pnnbao97/VieNeu-TTS)
