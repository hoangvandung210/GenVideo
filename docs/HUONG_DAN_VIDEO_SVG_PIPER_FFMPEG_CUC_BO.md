# Hướng dẫn tạo video cục bộ bằng SVG + Piper/VieNeu-TTS + FFmpeg

Hướng dẫn này giúp tạo một video motion graphics có lời thuyết minh chỉ bằng các công cụ chạy cục bộ:

* Hình ảnh cảnh SVG do bạn hoặc GPT tạo,
* Piper hoặc VieNeu-TTS để tạo giọng đọc ngoại tuyến,
* `resvg-py` để chuyển SVG thành ảnh raster,
* FFmpeg để tạo chuyển động pan/zoom, ghép cảnh, ghép âm thanh và kiểm tra đầu ra.

Không cần API key. Chỉ cần Internet một lần để cài package và tải mô hình giọng đọc.

## 1. Thiết lập một lần

Mở PowerShell tại thư mục gốc của repository.

```powershell
python -m pip install --user piper-tts resvg-py
ffmpeg -version
ffprobe -version
```

Tải mô hình Piper tiếng Việt một lần:

```powershell
New-Item -ItemType Directory -Force "models\piper\vi_VN-vais1000-medium" | Out-Null

Invoke-WebRequest `
  "https://huggingface.co/rhasspy/piper-voices/resolve/main/vi/vi_VN/vais1000/medium/vi_VN-vais1000-medium.onnx?download=true" `
  -OutFile "models\piper\vi_VN-vais1000-medium\vi_VN-vais1000-medium.onnx"

Invoke-WebRequest `
  "https://huggingface.co/rhasspy/piper-voices/resolve/main/vi/vi_VN/vais1000/medium/vi_VN-vais1000-medium.onnx.json?download=true" `
  -OutFile "models\piper\vi_VN-vais1000-medium\vi_VN-vais1000-medium.onnx.json"
```

Tùy chọn VieNeu-TTS tiếng Việt chất lượng cao hơn chạy CPU/ONNX. VieNeu được cài trong `.venv-vieneu` riêng vì stack ONNX không tương thích với Python 3.14 của dự án. VieNeu v3 Turbo dùng `sea-g2p` đi kèm SDK, nên không cần cài eSpeak NG hoặc quyền Administrator.

```powershell
python -m pip install --upgrade uv
python -m uv python install 3.12
python -m uv venv .venv-vieneu --python 3.12
python -m uv pip install --python .\.venv-vieneu\Scripts\python.exe vieneu
```

Kiểm tra provider VieNeu đã sẵn sàng:

```powershell
python -c "from tools.tool_registry import registry; registry.discover(); print(next(t.get_status().value for t in registry.get_by_capability('tts') if t.name == 'vieneu_tts'))"
```

## 2. Cấu hình mẫu: **Tại sao chúng ta nằm mơ?** — 9:16, 30 giây

Tạo các thư mục dự án và biến cấu hình render.

```powershell
$Project = "why-do-we-dream"
$Root = "projects\$Project"
$Width = 1080
$Height = 1920
$Fps = 30
$Duration = 30

New-Item -ItemType Directory -Force `
  "$Root\artifacts", "$Root\assets\images", "$Root\assets\audio", "$Root\renders" | Out-Null
```

Tạo file `projects\why-do-we-dream\artifacts\narration.txt` với mã hóa UTF-8. Đây là bản nháp khoảng 30 giây; bạn có thể thay bằng kịch bản do GPT tạo khi cần.

```text
Tại sao chúng ta nằm mơ? Trong khi ngủ, não bộ hoàn toàn không ngừng hoạt động. Trong giấc ngủ REM, não trộn lẫn ký ức, cảm xúc và những mảnh tưởng tượng thành các câu chuyện sống động. Một số giấc mơ có thể giúp chúng ta xử lý cảm xúc. Những giấc mơ khác có thể mô phỏng các tình huống có thể xảy ra, hoặc đơn giản chỉ phản ánh hoạt động tự phát của não. Các nhà khoa học vẫn còn tranh luận về mục đích chính xác của giấc mơ. Nhưng mỗi giấc mơ đều cho thấy rằng vào ban đêm, não của bạn vẫn đang bận rộn tìm cách hiểu thế giới xung quanh.
```

Tạo năm cảnh SVG tại đúng các đường dẫn sau. Mỗi SVG phải sử dụng `width="1080" height="1920" viewBox="0 0 1080 1920"`.

```text
projects\why-do-we-dream\assets\images\sc1-hook.svg
projects\why-do-we-dream\assets\images\sc2-rem.svg
projects\why-do-we-dream\assets\images\sc3-memory.svg
projects\why-do-we-dream\assets\images\sc4-theories.svg
projects\why-do-we-dream\assets\images\sc5-close.svg
```

Kế hoạch cảnh gợi ý:

| Cảnh           | Thời lượng | Hướng dẫn hình ảnh                                                       |
| -------------- | ---------: | ------------------------------------------------------------------------ |
| `sc1-hook`     |     4 giây | Một người đang ngủ, dấu hỏi lơ lửng, tiêu đề: “Tại sao chúng ta nằm mơ?” |
| `sc2-rem`      |     6 giây | Hình não cách điệu và dạng sóng giấc ngủ REM                             |
| `sc3-memory`   |     7 giây | Các thẻ ký ức và biểu tượng cảm xúc hòa vào một đám mây giấc mơ          |
| `sc4-theories` |     8 giây | Ba nhánh rõ ràng: cảm xúc, mô phỏng tình huống và hoạt động tự phát      |
| `sc5-close`    |     5 giây | Bầu trời đêm yên tĩnh và thông điệp kết thúc                             |

Dùng prompt GPT sau để tạo mã SVG cho từng cảnh:

```text
Tạo một SVG độc lập hoàn chỉnh cho video giáo dục dọc 1080x1920.
Chủ đề: Tại sao chúng ta nằm mơ?
Cảnh: [CHÈN MÔ TẢ CẢNH].
Phong cách: motion graphics khoa học tối giản, nền xanh navy đậm, điểm nhấn màu cyan và tím,
chữ sans-serif tương phản cao, không dùng ảnh ngoài, không dùng gradient cần tài nguyên bên ngoài.
Chỉ trả về mã SVG. Đặt width="1080", height="1920" và viewBox="0 0 1080 1920".
Giữ toàn bộ chữ quan trọng trong vùng an toàn x=90..990 và y=180..1680.
```

## 3. Tạo lời thuyết minh ngoại tuyến

Chọn **một** trong hai lựa chọn bên dưới. Cả hai cùng tạo `assets\audio\narration.wav`, nên các bước SVG và FFmpeg sau đó không thay đổi.

### Lựa chọn A — Piper: nhẹ, ổn định

Dự án có bản sửa lỗi UTF-8 trên Windows trong `tools/audio/piper_tts.py`. Dùng lệnh sau để tiếng Việt và các nội dung Unicode khác được đọc an toàn từ file UTF-8.

```powershell
$piperScripts = python -c "import sysconfig; print(sysconfig.get_path('scripts'))"
$env:Path = "$piperScripts;$env:Path"
$env:PYTHONUTF8 = "1"

python -c "
from pathlib import Path
from tools.audio.piper_tts import PiperTTS

project = r'projects/why-do-we-dream'
text = Path(project + r'/artifacts/narration.txt').read_text(encoding='utf-8')
result = PiperTTS().execute({
    'text': text,
    'model': r'models/piper/vi_VN-vais1000-medium/vi_VN-vais1000-medium.onnx',
    'length_scale': 1.15,
    'sentence_silence': 0.22,
    'output_path': project + r'/assets/audio/narration.wav'
})
print(result.success, result.error or result.data)
"

ffprobe -v error -show_entries format=duration `
  -of default=noprint_wrappers=1:nokey=1 `
  "$Root\assets\audio\narration.wav"
```

Nếu lời đọc quá nhanh, hãy tăng `length_scale`; nếu quá chậm, hãy giảm giá trị này. Điều chỉnh mỗi lần `0.1` rồi tạo lại cho đến khi thời lượng gần với mục tiêu.

### Lựa chọn B — VieNeu-TTS: giọng tiếng Việt tự nhiên hơn

Lệnh này dùng provider `vieneu_tts` đã tích hợp trong dự án. Giọng preset mặc định là `Phạm Tuyên`, phong cách mặc định `tu_nhien`, và lần chạy đầu sẽ tải model vào Hugging Face cache. Sau lần đó có thể chạy offline.

```powershell
$env:PYTHONUTF8 = "1"

python -c "
from pathlib import Path
from tools.audio.vieneu_tts import VieNeuTTS

project = r'projects/why-do-we-dream'
text = Path(project + r'/artifacts/narration.txt').read_text(encoding='utf-8')
result = VieNeuTTS().execute({
    'text': text,
    'style': 'tu_nhien',
    'precision': 'int8',
    'output_path': project + r'/assets/audio/narration.wav'
})
print(result.success, result.error or result.data)
"

ffprobe -v error -show_entries format=duration `
  -of default=noprint_wrappers=1:nokey=1 `
  "$Root\assets\audio\narration.wav"
```

Các phong cách VieNeu là `tu_nhien`, `tin_tuc` và `doc_truyen`. Để chọn một giọng preset khác, tạo file Python mã hóa UTF-8 và thêm `"voice": "Tên giọng"` vào `VieNeuTTS().execute(...)`; không truyền tên có dấu qua PowerShell pipe vì code page Windows có thể làm hỏng dấu tiếng Việt.

## 4. Chuyển file SVG thành PNG

```powershell
python -c "
from pathlib import Path
import resvg_py

src = Path(r'projects/why-do-we-dream/assets/images')
dst = Path(r'projects/why-do-we-dream/renders')

for svg in src.glob('sc*.svg'):
    png = dst / f'{svg.stem}.png'
    png.write_bytes(resvg_py.svg_to_bytes(
        svg_path=str(svg), width=1080, height=1920
    ))
    print(png)
"
```

## 5. Thêm chuyển động cục bộ cho từng cảnh

Đoạn lệnh này tạo hiệu ứng phóng to nhẹ cho mỗi ảnh tĩnh, nhờ đó sinh ra các khung hình video thực thay vì chỉ là slideshow tĩnh.

```powershell
$Scenes = @(
  @{ Id = "sc1-hook";     Seconds = 4 },
  @{ Id = "sc2-rem";      Seconds = 6 },
  @{ Id = "sc3-memory";   Seconds = 7 },
  @{ Id = "sc4-theories"; Seconds = 8 },
  @{ Id = "sc5-close";    Seconds = 5 }
)

foreach ($Scene in $Scenes) {
  ffmpeg -hide_banner -loglevel error -y `
    -loop 1 -framerate $Fps -t $Scene.Seconds `
    -i "$Root\renders\$($Scene.Id).png" `
    -vf "zoompan=z='min(zoom+0.00035,1.09)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=${Width}x${Height}:fps=$Fps,format=yuv420p" `
    -an -c:v libx264 -crf 18 -preset medium -movflags +faststart `
    "$Root\renders\$($Scene.Id).mp4"

  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
```

## 6. Ghép cảnh, thêm âm thanh và xuất MP4

```powershell
$ConcatLines = $Scenes | ForEach-Object { "file '$($_.Id).mp4'" }
$ConcatLines | Set-Content -Encoding ascii "$Root\renders\concat.txt"

ffmpeg -hide_banner -loglevel error -y `
  -f concat -safe 0 -i "$Root\renders\concat.txt" `
  -i "$Root\assets\audio\narration.wav" `
  -filter_complex "[1:a]apad=pad_dur=$Duration[a]" `
  -map 0:v -map "[a]" -t $Duration `
  -c:v libx264 -crf 18 -preset medium `
  -c:a aac -b:a 192k -ar 48000 `
  -pix_fmt yuv420p -movflags +faststart `
  "$Root\renders\final.mp4"
```

File đầu ra:

```text
projects\why-do-we-dream\renders\final.mp4
```

## 7. Kiểm tra và xem lại

```powershell
ffprobe -v error `
  -show_entries format=duration,size:stream=codec_name,codec_type,width,height,r_frame_rate `
  -of json "$Root\renders\final.mp4"

$Cursor = 0
foreach ($Scene in $Scenes) {
  $Midpoint = $Cursor + ($Scene.Seconds / 2)
  ffmpeg -hide_banner -loglevel error -y `
    -ss $Midpoint -i "$Root\renders\final.mp4" -frames:v 1 `
    "$Root\renders\$($Scene.Id)-review.png"
  $Cursor += $Scene.Seconds
}
```

Mở năm file `*-review.png`. Kiểm tra chữ có hiển thị rõ trong vùng an toàn hay không, có hình ảnh quan trọng nào bị cắt không, và từng cảnh có khớp với kịch bản hay không.

## Tái sử dụng cho bất kỳ chủ đề hoặc định dạng nào

Chỉ cần thay đổi các mục sau:

| Nhu cầu          | Nội dung cần thay đổi                                                                                  |
| ---------------- | ------------------------------------------------------------------------------------------------------ |
| Chủ đề           | `$Project`, `narration.txt` và nội dung SVG                                                            |
| Thời lượng video | `$Duration` và `Seconds` của các cảnh; tổng thời lượng các cảnh phải bằng `$Duration`                  |
| Video dọc 9:16   | `$Width = 1080`, `$Height = 1920`                                                                      |
| Video ngang 16:9 | `$Width = 1920`, `$Height = 1080`; đặt SVG viewBox thành `0 0 1920 1080`                               |
| Video vuông 1:1  | `$Width = 1080`, `$Height = 1080`; đặt SVG viewBox thành `0 0 1080 1080`                               |
| Số lượng cảnh    | Thêm hoặc xóa mục trong `$Scenes`; dùng các file `sc*.svg` tương ứng                                   |
| Giọng đọc        | Chọn Piper (nhẹ) hoặc VieNeu-TTS (tự nhiên hơn) tại bước 3                                             |
| Tốc độ lời đọc   | `length_scale` của Piper; với VieNeu, giữ kịch bản đủ ngắn và kiểm tra thời lượng WAV trước khi render |

Giữ tên trong `$Scenes`, tên các file SVG và kế hoạch cảnh giống nhau. Đây là quy ước đặt tên duy nhất mà các lệnh trên yêu cầu.
