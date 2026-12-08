"""运行 python tests/打包完整性.py —— 打好的挂件包里「该有的东西」一件都不能少。

⚠ 为什么有这一条（2026-11-28 踩的）：
   拿错打包环境打出来的包，PyInstaller 照样报 `Build complete`，只是**悄悄少一堆 dll**
   （sherpa_onnx / onnxruntime / portaudio …）。包里没语音库，程序能起来、能看界面，
   一说话就哑。当天就是这么把 76.8 MB 的错误包先推上去了，比 1.8.4 那份少了 50 个文件。
   所以：**打包完先跑这个，过了再推。**

用法：
    python tests/打包完整性.py [产物目录]
默认产物目录是 C:\\fsbuild\\app\\dist\\鱼搭子
"""
import os
import sys
from pathlib import Path

默认产物 = Path(r'C:\fsbuild\app\dist\鱼搭子')

# 缺一样就说明打包环境不对（不是「可选功能没开」，是根本没带进去）
必须有 = [
    '鱼搭子.exe',
    r'_internal\onnxruntime.dll',
    r'_internal\sherpa_onnx\lib\_sherpa_onnx.cp312-win_amd64.pyd',
    r'_internal\sherpa-onnx-c-api.dll',
    r'_internal\asr_models\silero_vad.onnx',
    r'_internal\assets\鱼搭子.ico',
    r'_internal\_sounddevice_data\portaudio-binaries\libportaudio64bit-asio.dll',
]

# 整个目录小成这样，一定是漏了一大批东西（正常 210~225 MB）
最小体积MB = 200


def 数一数(目录):
    files = [p for p in Path(目录).rglob('*') if p.is_file()]
    return len(files), sum(p.stat().st_size for p in files) / 1048576


def 查(产物):
    失败 = []
    产物 = Path(产物)
    if not 产物.is_dir():
        return ['产物目录不存在：%s' % 产物]

    缺 = [x for x in 必须有 if not (产物 / x).exists()]
    for x in 缺:
        失败.append('少了：' + x)

    个数, 体积 = 数一数(产物)
    if 体积 < 最小体积MB:
        失败.append('整个目录才 %.1f MB（正常 210~225 MB）—— 八成是打包环境没装语音库' % 体积)

    # 跟上一版放着的 zip 对一眼：文件数不能差太多
    上版 = sorted(Path(__file__).resolve().parents[1].glob('fish-buddy-v*.zip'))
    if 上版:
        import zipfile
        with zipfile.ZipFile(上版[-1]) as z:
            上版个数 = len([n for n in z.namelist() if not n.endswith('/')])
        if 上版个数 and abs(个数 - 上版个数) > max(20, 上版个数 * 0.05):
            失败.append('文件数 %d，跟上一版（%s）的 %d 差太多'
                        % (个数, 上版[-1].name, 上版个数))
    else:
        上版个数 = None

    return 失败, 个数, 体积, 上版个数


def main():
    产物 = sys.argv[1] if len(sys.argv) > 1 else 默认产物
    结果 = 查(产物)
    if isinstance(结果, list):
        for x in 结果:
            print('❌ ' + x)
        return 1
    失败, 个数, 体积, 上版个数 = 结果
    print('产物：%s' % 产物)
    print('文件 %d 个 / %.1f MB%s' % (个数, 体积, '' if 上版个数 is None else '（上一版 %d 个）' % 上版个数))
    for x in 必须有:
        print('  ✓ ' + x)
    if 失败:
        for x in 失败:
            print('❌ ' + x)
        return 1
    print('✅ 该有的一件不少，可以推了')
    return 0


if __name__ == '__main__':
    sys.exit(main())
