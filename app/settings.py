"""设置页：分页的，不再堆成一长条。

左列点哪页就显示哪页：**语音 / 陪看 / 游戏 / 连接 / 桌面 / 关于**；
每一页都能上下滚（鼠标滚轮也行），窗口拉大拉小都跟着变。

1) 语音（电话和陪看共用一套，只装**一种**模型：SenseVoice）+ 麦克风
2) 连接（端口 / 会话 id / 回话递回）
3) 陪看（字幕送不送 / 要不要带麦克风 / 多久自己说一句）
4) 桌面（快捷方式 / 开机就浮出来）
5) 关于（版本、模型放哪、配置放哪）

界面这块只读配置、只写配置；真正干活（下载、建快捷方式）都在别的地方。
"""
import os
import subprocess
import sys
import tkinter as tk

import ear
import models
import paths
import version


def _造试图():
    """画一张「白底黑字」的测试图，用来真跑一次识别。

    ⭐ 1.7.11：测显卡不能只看「识别器造出来没有」—— 得真喂它一张图。
       字取得大、黑白分明，免得因为图太小认不出，反过来冤枉显卡。
    """
    from PIL import Image, ImageDraw, ImageFont
    图 = Image.new('RGB', (560, 140), 'white')
    画 = ImageDraw.Draw(图)
    字 = None
    for 名 in ('msyh.ttc', 'simhei.ttf', 'simsun.ttc'):
        try:
            字 = ImageFont.truetype(os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts', 名), 72)
            break
        except Exception:
            字 = None
    if 字 is None:
        try:
            字 = ImageFont.load_default()
        except Exception:
            字 = None
    文本 = '鱼搭子测试一二三'
    try:
        框 = 画.textbbox((0, 0), 文本, font=字) if 字 else None
        宽 = (框[2] - 框[0]) if 框 else 400
        高 = (框[3] - 框[1]) if 框 else 72
    except Exception:
        宽, 高 = 400, 72
    画.text(((560 - 宽) // 2, (140 - 高) // 2 - 8), 文本, fill='black', font=字)
    return 图

淡底 = '#dcebf3'
淡卡 = '#edf5fa'
淡线 = '#b6cbd8'
字深 = '#304858'
字次 = '#718797'
绿 = '#2f8f63'
红 = '#c0566a'
蓝 = '#2f7fb8'

字号 = 9
字标 = 10


def 建桌面快捷方式(应用名='鱼搭子', 目标=None, 参数='', 图标=''):
    """在桌面放一个快捷方式；打包后指 exe，源码跑的时候指 pythonw + ball.py。"""
    桌面 = os.path.join(os.path.expanduser('~'), 'Desktop')
    if not os.path.isdir(桌面):
        桌面 = os.path.join(os.environ.get('USERPROFILE', ''), 'Desktop')
    快捷 = os.path.join(桌面, 应用名 + '.lnk')
    目标 = 目标 or sys.executable
    脚本 = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');"
        "$s.TargetPath='{exe}';$s.Arguments='{args}';$s.WorkingDirectory='{wd}';"
        "{ico}$s.Save()"
    ).format(
        lnk=快捷.replace("'", "''"),
        exe=目标.replace("'", "''"),
        args=参数.replace("'", "''"),
        wd=paths.程序目录().replace("'", "''"),
        ico=("$s.IconLocation='%s';" % 图标.replace("'", "''")) if 图标 else '',
    )
    try:
        完成 = subprocess.run(
            ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', 脚本],
            capture_output=True, timeout=25, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        return (完成.returncode == 0 and os.path.exists(快捷)), 快捷
    except Exception as e:
        return False, str(e)


def 放启动项(应用名='鱼搭子'):
    """放到「启动」文件夹里 —— 开机就浮出来（不是注册表，卸载就是删这个文件）。"""
    启动 = os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup')
    if not os.path.isdir(启动):
        return False, '找不到「启动」文件夹'
    快捷 = os.path.join(启动, 应用名 + '.lnk')
    桌面快捷, _ = 建桌面快捷方式(应用名, 图标=os.path.join(paths.资源目录(), 'assets', '鱼搭子.ico'))
    if not 桌面快捷:
        return False, '快捷方式没建出来'
    import shutil
    try:
        shutil.copyfile(os.path.join(os.path.expanduser('~'), 'Desktop', 应用名 + '.lnk'), 快捷)
        return True, 快捷
    except Exception as e:
        return False, str(e)


class 设置页:
    """分页设置：左列点页签，右边一页一页看，每页都能滚。"""

    页名 = ('语音', '陪看', '游戏', '全局', '连接', '关于')

    def __init__(self, 父, 应用):
        self.父 = 父
        self.应用 = 应用
        self.配置 = dict(应用.配置)
        self.下载 = models.一下载器()
        self.说 = tk.StringVar(value='')
        self.框 = tk.Frame(父, bg=淡底)
        self.页们 = {}          # 页名 -> (外套, 内容框)
        self.按钮们 = {}
        self.画们 = []          # 每页那个 Canvas（自测要看有没有滚）
        self.当前 = ''
        self._建()

    # ---------- 外壳 ----------
    def _建(self):
        self.框.pack(fill='both', expand=True)

        顶 = tk.Frame(self.框, bg=淡底)
        顶.pack(fill='x', padx=12, pady=(8, 2))
        tk.Label(顶, text='鱼搭子', bg=淡底, fg=字深, anchor='w',
                 font=('Microsoft YaHei UI', 13, 'bold')).pack(side='left')
        tk.Label(顶, text='v' + version.版本号, bg=淡底, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left', padx=(8, 0), pady=(5, 0))
        tk.Label(顶, text='点左边一项，改那一项', bg=淡底, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='right', pady=(5, 0))

        身 = tk.Frame(self.框, bg=淡底)
        身.pack(fill='both', expand=True, padx=(8, 10), pady=(4, 0))

        左 = tk.Frame(身, bg=淡底)
        左.pack(side='left', fill='y', padx=(0, 8), pady=(2, 0))
        self.右 = tk.Frame(身, bg=淡底)
        self.右.pack(side='left', fill='both', expand=True)

        for 名 in self.页名:
            b = tk.Button(左, text=名, command=lambda n=名: self._切(n),
                          bg=淡底, fg=字深, relief='flat', anchor='w', padx=12, pady=4,
                          activebackground=淡卡, activeforeground=字深,
                          font=('Microsoft YaHei UI', 字标), width=5)
            b.pack(fill='x', pady=1)
            self.按钮们[名] = b

        self._建语音()
        self._建陪看()
        self._建游戏()
        self._建全局()
        self._建连接()
        self._建关于()

        self.说标签 = tk.Label(self.框, textvariable=self.说, bg=淡底, fg=字次, anchor='w',
                              font=('Microsoft YaHei UI', 8), wraplength=520, justify='left')
        self.说标签.pack(fill='x', padx=12, pady=(2, 8))

        self._切('语音')
        self._刷语音状态()
        self._刷麦克风()
        self._轮询()

    def _切(self, 名):
        for 外套, _ in self.页们.values():
            外套.pack_forget()
        self.页们[名][0].pack(fill='both', expand=True)
        for k, b in self.按钮们.items():
            b.configure(bg=(淡卡 if k == 名 else 淡底), fg=(蓝 if k == 名 else 字深))
        self.当前 = 名
        # ⭐ 0.6.3：没有滚动条了，滚轮就是唯一的滚法 —— 挂到整窗上，鼠标在哪个控件上都能滚
        try:
            画 = self.画们[self.页名.index(名)]
            self.框.bind_all('<MouseWheel>', lambda e, c=画: c.yview_scroll(-1 * int(getattr(e, 'delta', 0) / 120), 'units'))
        except Exception:
            pass

    def 本页要多宽(self):
        """当前这页内容**真正需要**多宽（用来把窗口撑开）。

        ⚠ 为什么不能直接量内层 Frame：它被 `itemconfigure(width=画宽)` 强制成窗口宽了，
          `winfo_reqwidth` 不再反映内容。所以量它**每个子卡**的 reqwidth 取最大。
        """
        try:
            内 = (self.页们.get(self.当前) or (None, None))[1]
            if 内 is None:
                return 0
            最 = 0
            for 子 in 内.winfo_children():
                try:
                    最 = max(最, int(子.winfo_reqwidth()))
                except Exception:
                    pass
            return 最 + 48          # 卡片左右的留白
        except Exception:
            return 0


    def _新页(self, 名):
        """一页 = 一个能上下滚的容器（内容比窗口高也能看全）。

        ⭐ 0.6.3：**不画滚动条**了 —— 滚轮 / 触控板照样能滚。
        """
        外套 = tk.Frame(self.右, bg=淡底)
        画 = tk.Canvas(外套, bg=淡底, highlightthickness=0, bd=0)
        画.pack(side='left', fill='both', expand=True)
        内 = tk.Frame(画, bg=淡底)
        窗 = 画.create_window((0, 0), window=内, anchor='nw')

        def 修(*_):
            try:
                画.configure(scrollregion=画.bbox('all'))
            except Exception:
                pass

        内.bind('<Configure>', 修)
        画.bind('<Configure>', lambda e: (画.itemconfigure(窗, width=e.width), 修()))

        def 滚(e):
            try:
                画.yview_scroll(-1 * int(getattr(e, 'delta', 0) / 120), 'units')
            except Exception:
                pass

        # 鼠标在页上滚 = 滚这一页（Tk 不会把滚轮事件转给父控件，只能进出时挂/摘）
        画.bind('<Enter>', lambda e: 画.bind_all('<MouseWheel>', 滚))
        画.bind('<Leave>', lambda e: 画.unbind_all('<MouseWheel>'))

        self.页们[名] = (外套, 内)
        self.画们.append(画)
        return 内

    def _标题(self, 父, 文):
        tk.Label(父, text=文, bg=淡底, fg=字深, anchor='w', justify='left', wraplength=460,
                 font=('Microsoft YaHei UI', 字标, 'bold')).pack(fill='x', pady=(10, 4))

    def _卡(self, 父):
        卡 = tk.Frame(父, bg=淡卡, padx=10, pady=8)
        卡.pack(fill='x', pady=(0, 6))
        return 卡

    # ---------- 1 语音 ----------
    def _建语音(self):
        框 = self._新页('语音')
        self._标题(框, '语音')
        卡 = self._卡(框)
        self.语音状态 = tk.Label(卡, text='', bg=淡卡, fg=字次, anchor='w', justify='left',
                                 wraplength=430, font=('Microsoft YaHei UI', 字号))
        self.语音状态.pack(fill='x')
        # ⭐ 1.5.9：识别模型三档可选 —— 以前只剩最大那一份，普通电脑的 CPU 吃不消
        # ⭐ 1.6.4：分两栏 —— 上面是「没有 N 卡」（现有三档，全跑 CPU），下面是「有 N 卡」。
        #    以前三档平铺成一行行，谁也看不出「我这台该选哪个」；现在按**你是什么显卡**分组。
        模头 = tk.Frame(卡, bg=淡卡)
        模头.pack(fill='x', pady=(10, 2))
        tk.Label(模头, text='识别模型', bg=淡卡, fg=字深, anchor='w',
                 font=('Microsoft YaHei UI', 字标, 'bold')).pack(side='left')
        self.模型选 = tk.StringVar(value=paths.可用档() or paths.当前语音档())
        self.模型状态们 = {}

        # ---------- 第一栏：没有 NVIDIA 显卡 ----------
        栏一 = tk.Frame(卡, bg=淡卡)
        栏一.pack(fill='x', pady=(8, 0))
        头一 = tk.Frame(栏一, bg='#e3eef6')
        头一.pack(fill='x')
        tk.Label(头一, text='① 没有 NVIDIA 显卡（AMD / 核显 / 就用 CPU）', bg='#e3eef6', fg=字深,
                 anchor='w', font=('Microsoft YaHei UI', 字号, 'bold')).pack(fill='x', padx=6, pady=3)
        tk.Label(栏一, text='这三档都跑在 CPU 上：小的省、大的准。', bg=淡卡, fg=字次, anchor='w',
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(3, 2))
        for 档 in paths.语音档顺序:
            项 = paths.语音档们[档]
            行档 = tk.Frame(栏一, bg=淡卡)
            行档.pack(fill='x')
            tk.Radiobutton(行档, text='%s　%s' % (项['名'], 项['说']),
                           value=档, variable=self.模型选,
                           command=lambda d=档: self._选模型(d),
                           bg=淡卡, fg=字深, selectcolor=淡卡, activebackground=淡卡,
                           highlightthickness=0, anchor='w',
                           font=('Microsoft YaHei UI', 字号)).pack(side='left')
            状 = tk.Label(行档, text='', bg=淡卡, fg=字次, anchor='w',
                          font=('Microsoft YaHei UI', 8))
            状.pack(side='left', padx=(8, 0))
            self.模型状态们[档] = 状

        # ---------- 第二栏：有 NVIDIA 显卡 ----------
        栏二 = tk.Frame(卡, bg=淡卡)
        栏二.pack(fill='x', pady=(12, 0))
        头二 = tk.Frame(栏二, bg='#e6f2e9')
        头二.pack(fill='x')
        tk.Label(头二, text='② 有 NVIDIA 显卡（用显卡跑，几乎不占 CPU）', bg='#e6f2e9', fg=字深,
                 anchor='w', font=('Microsoft YaHei UI', 字号, 'bold')).pack(fill='x', padx=6, pady=3)
        tk.Label(栏二, text='要单独下一个 GPU 引擎；下完自动试跑一次，通过了才给你选。',
                 bg=淡卡, fg=字次, anchor='w', justify='left', wraplength=430,
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(3, 4))
        行卡 = tk.Frame(栏二, bg=淡卡)
        行卡.pack(fill='x')
        # ⚠ 「用显卡跑」是**另一个变量**：模型档（三选一）和设备（cpu/cuda）是两件事。
        #   以前想把它做成第四档 —— 那样 `档目录`/`档就绪` 全都要改，还会把 config 写成一个没有目录的档。
        self.设备选 = tk.StringVar(value=paths.当前设备())
        self.N卡选 = tk.Radiobutton(行卡, text='用显卡跑（快、不吃 CPU）',
                                    value='cuda', variable=self.设备选,
                                    command=self._选N卡,
                                    bg=淡卡, fg=字深, selectcolor=淡卡, activebackground=淡卡,
                                    highlightthickness=0, anchor='w',
                                    font=('Microsoft YaHei UI', 字号))
        self.N卡选.pack(side='left')
        self.N卡状 = tk.Label(行卡, text='', bg=淡卡, fg=字次, anchor='w',
                             font=('Microsoft YaHei UI', 8))
        self.N卡状.pack(side='left', padx=(8, 0))
        self.已装CUDA = tk.BooleanVar(value=bool(self.配置.get('我已装CUDA', False)))
        tk.Checkbutton(栏二, text='我已经装过 CUDA 12 + cuDNN 9（只下 192MB 的引擎）',
                       variable=self.已装CUDA, command=self._存已装CUDA,
                       bg=淡卡, fg=字次, activebackground=淡卡, selectcolor=淡卡, anchor='w',
                       font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(4, 0))
        行N卡 = tk.Frame(栏二, bg=淡卡)
        行N卡.pack(fill='x', pady=(6, 0))
        # ⚠ 1.6.6：**「装文件」和「能不能用显卡」是两件事**，以前合成一个按钮 ——
        #   结果文件装过之后按钮变成「重新测一次」，AMD 的人就再也点不到下载了（她本人在 AMD 上就是这么卡住的）。
        #   现在两个独立按钮：装（随时能点）、测（装好才有意义）。
        self.N卡钮 = tk.Button(行N卡, text='装 GPU 引擎', command=self._点装N卡,
                              bg='#cbdae5', fg=字深, relief='flat',
                              font=('Microsoft YaHei UI', 字号), pady=3, padx=10)
        self.N卡钮.pack(side='left')
        self.N卡测钮 = tk.Button(行N卡, text='重新测一次', command=self._开始自检,
                                bg='#e7eef4', fg=字深, relief='flat',
                                font=('Microsoft YaHei UI', 8), pady=3, padx=8)
        self.N卡测钮.pack(side='left', padx=(6, 0))
        self.N卡进度 = tk.Label(行N卡, text='', bg=淡卡, fg=字次, anchor='w',
                               font=('Microsoft YaHei UI', 8))
        self.N卡进度.pack(side='left', padx=(8, 0))
        self._刷N卡状态()
        tk.Label(行N卡, text='　要 NVIDIA 显卡；AMD / 核显选了也用不了', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')

        self.进度条 = tk.Canvas(卡, height=8, bg='#d5e3ee', highlightthickness=0, bd=0)
        self.进度条.pack(fill='x', pady=(6, 4))
        self.进度件 = self.进度条.create_rectangle(0, 0, 0, 8, fill=蓝, width=0)
        self.语音说明 = tk.Label(卡, text='', bg=淡卡, fg=字次, anchor='w', justify='left',
                                 wraplength=430, font=('Microsoft YaHei UI', 8))
        self.语音说明.pack(fill='x')
        行 = tk.Frame(卡, bg=淡卡)
        行.pack(fill='x', pady=(8, 0))
        self.装钮 = tk.Button(行, text='装语音（约 240MB，只下一次）', command=self._点装,
                            bg=蓝, fg='#ffffff', relief='flat', font=('Microsoft YaHei UI', 字号), pady=4)
        self.装钮.pack(side='left')
        self.停钮 = tk.Button(行, text='停', command=self._点停,
                            bg='#cbdae5', fg=字深, relief='flat', font=('Microsoft YaHei UI', 字号), pady=4)
        self.停钮.pack(side='left', padx=(8, 0))
        # ⭐ 1.5.9：网上下不动的保底入口 —— 自己下好两个文件，直接放进去
        self.手装钮 = tk.Button(行, text='我自己下好了…', command=self._手装,
                              bg='#cbdae5', fg=字深, relief='flat', font=('Microsoft YaHei UI', 字号), pady=4)
        self.手装钮.pack(side='left', padx=(8, 0))
        # ⭐ 麦克风：默认跟着系统走；别人的机器上系统默认常常不是他想用的那只
        卡麦 = self._卡(框)
        麦头 = tk.Frame(卡麦, bg=淡卡)
        麦头.pack(fill='x')
        tk.Label(麦头, text='麦克风（电话用哪只）', bg=淡卡, fg=字深, anchor='w',
                 font=('Microsoft YaHei UI', 字标, 'bold')).pack(side='left')
        tk.Button(麦头, text='刷新', command=self._刷麦克风, bg='#cbdae5', fg=字深,
                  relief='flat', font=('Microsoft YaHei UI', 8), pady=1).pack(side='right')
        行麦 = tk.Frame(卡麦, bg=淡卡)
        行麦.pack(fill='x', pady=(6, 0))
        self.麦表 = {}
        self.麦选 = tk.StringVar(value='（系统默认）')
        self.麦框 = tk.OptionMenu(行麦, self.麦选, '（系统默认）')
        self.麦框.configure(bg='#ffffff', fg=字深, activebackground='#e8f1f7',
                            relief='flat', anchor='w', highlightthickness=1,
                            highlightbackground=淡线, font=('Microsoft YaHei UI', 字号))
        try:
            self.麦框['menu'].configure(bg='#ffffff', fg=字深,
                                       font=('Microsoft YaHei UI', 字号))
        except Exception:
            pass
        self.麦框.pack(side='left', fill='x', expand=True, ipady=1)
        self.麦说明 = tk.Label(卡麦, text='', bg=淡卡, fg=字次, anchor='w', justify='left',
                             wraplength=430, font=('Microsoft YaHei UI', 8))
        self.麦说明.pack(fill='x', pady=(4, 0))

        # ⭐ 0.5.0：说完之后安静多久才算一句
        卡断 = self._卡(框)
        tk.Label(卡断, text='怎么算「一句话说完」', bg=淡卡, fg=字深, anchor='w',
                 font=('Microsoft YaHei UI', 字标, 'bold')).pack(fill='x')
        行断 = tk.Frame(卡断, bg=淡卡)
        行断.pack(fill='x', pady=(6, 0))
        tk.Label(行断, text='安静', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.静音秒 = tk.StringVar(value=str(self.配置.get('断句静音秒', 2.0)))
        框静 = tk.Entry(行断, textvariable=self.静音秒, width=5, bg='#ffffff', relief='flat',
                       font=('Microsoft YaHei UI', 字号), highlightthickness=1,
                       highlightbackground=淡线)
        框静.pack(side='left', padx=6, ipady=3)
        tk.Label(行断, text='秒不动，就算这句说完了', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.断已存 = tk.Label(行断, text='', bg=淡卡, fg='#3f7a4f',
                              font=('Microsoft YaHei UI', 9))
        self.断已存.pack(side='left', padx=(8, 0))
        框静.bind('<Return>', lambda e: (self._存语音(), self._闪存好(self.断已存), 'break')[-1])
        框静.bind('<FocusOut>', lambda e: self._存语音())
        框静.bind('<KeyRelease>', lambda e: self._排存(self.断已存, self._存语音))
        tk.Label(卡断, text='想事情、换口气停一两秒，都还算同一句；开小了会一句话被切成两半。'
                          '电话和陪看里「听声音」都用这个数（0.4～8 秒）。',
                 bg=淡卡, fg=字次, anchor='w', justify='left', wraplength=430,
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(6, 0))

        # ⭐ 1.6.3（issue #2）：收音门限（音量）—— 跟上面那个「安静几秒」是两回事
        卡音 = self._卡(框)
        tk.Label(卡音, text='多小声算没说话（收音门限）', bg=淡卡, fg=字深, anchor='w',
                 font=('Microsoft YaHei UI', 字标, 'bold')).pack(fill='x')
        行门 = tk.Frame(卡音, bg=淡卡)
        行门.pack(fill='x', pady=(6, 0))
        tk.Label(行门, text='低于', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.收音门限 = tk.StringVar(value=str(self.配置.get('收音门限', 0) or 0))
        框门 = tk.Entry(行门, textvariable=self.收音门限, width=5, bg='#ffffff', relief='flat',
                       font=('Microsoft YaHei UI', 字号), highlightthickness=1,
                       highlightbackground=淡线)
        框门.pack(side='left', padx=6, ipady=3)
        tk.Label(行门, text='% 的声音，就当没说话', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.门已存 = tk.Label(行门, text='', bg=淡卡, fg='#3f7a4f',
                              font=('Microsoft YaHei UI', 9))
        self.门已存.pack(side='left', padx=(8, 0))
        框门.bind('<Return>', lambda e: (self._存语音(), self._闪存好(self.门已存), 'break')[-1])
        框门.bind('<FocusOut>', lambda e: self._存语音())
        框门.bind('<KeyRelease>', lambda e: self._排存(self.门已存, self._存语音))
        # ⭐ 1.6.3：说明**一句一行**（糊成一整段最难读，用户一眼扫不到重点）
        for 句 in ('0 = 不挡（跟以前一样）。',
                   '开着功放、风扇、机械键盘时，背景声会被当成「有人在说话」送去识别。',
                   '低于这个音量的直接丢掉，连识别都不送。',
                   '不知道填多少：点下面「测一下」，它听两秒告诉你就该填几。',
                   '改完下次开麦生效，正在打的电话不会被打断。'):
            tk.Label(卡音, text=句, bg=淡卡, fg=字次, anchor='w', justify='left',
                     wraplength=430, font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(3, 0))
        行测 = tk.Frame(卡音, bg=淡卡)
        行测.pack(fill='x', pady=(6, 0))
        tk.Button(行测, text='测一下', command=self._测音量, bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=10).pack(side='left')
        tk.Label(行测, text='　听两秒，量一下现在的环境声', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.测音量说 = tk.Label(卡音, text='', bg=淡卡, fg='#3f7a4f', anchor='w', justify='left',
                               wraplength=430, font=('Microsoft YaHei UI', 8))
        self.测音量说.pack(fill='x', pady=(4, 0))

    # ---------- 第二栏：N 卡（GPU 引擎） ----------
    def _存已装CUDA(self):
        """「我已经装过 CUDA」这个勾 —— 只影响下多少东西。"""
        c = dict(paths.读配置() or {})
        c['我已装CUDA'] = bool(self.已装CUDA.get())
        try:
            if paths.写配置(c):
                self.配置.update(c)
                说 = ('好：只下 192MB 的引擎（CUDA / cuDNN 你自己装好了）'
                      if c['我已装CUDA'] else '好：引擎 + cuDNN + cuBLAS 一起下（约 1.4GB）')
                self.说.set(说)
        except Exception:
            pass

    def _存设备(self, 值):
        c = dict(paths.读配置() or {})
        c['语音设备'] = 'cuda' if 值 == 'cuda' else 'cpu'
        try:
            if paths.写配置(c):
                self.配置.update(c)
                self.应用.配置.update(c)
        except Exception:
            pass

    def _存OCR设备(self, 值):
        c = dict(paths.读配置() or {})
        c['ocr设备'] = 'cuda' if 值 == 'cuda' else 'cpu'
        try:
            if paths.写配置(c):
                self.配置.update(c)
                self.应用.配置.update(c)
                self.说.set('读字幕改用%s，下一段视频生效' % ('显卡' if c['ocr设备'] == 'cuda' else 'CPU'))
        except Exception:
            pass

    def _刷OCR状态(self):
        """按真实状态刷新：没装 / 装了没测 / 测过能用。"""
        try:
            import ocr
            _有 = ocr.有GPU运行时()
        except Exception:
            _有 = False
        真用显卡 = _有 and str(paths.读配置().get('ocr设备') or 'cpu') == 'cuda'
        if not _有:
            话 = '还没装'
        elif 真用显卡:
            话 = '✓ 在用显卡'
        else:
            话 = '✓ 已装（选上面那个才会用）'
        try:
            self.OCR状态.config(text=话, fg=('#2f8f63' if 真用显卡 else 字次))
        except Exception:
            pass
        try:
            self.OCR钮.config(text='重新下载' if _有 else '下载显卡版')
        except Exception:
            pass

    def _选OCR卡(self):
        值 = self.OCR设备.get()
        if 值 != 'cuda':
            self._存OCR设备('cpu')
            self.OCR说明.config(text='用 CPU 读字幕（稳，但吃 CPU）。')
            self._刷OCR状态()
            return
        try:
            import ocr
            if not ocr.有GPU运行时():
                self.OCR说明.config(text='还没下载显卡版。点下面「下载显卡版」，下完会自动试一次。')
                self.OCR设备.set('cpu')
                self._存OCR设备('cpu')
                return
        except Exception:
            pass
        self._存OCR设备('cuda')
        self._测OCR()

    def _测OCR(self):
        """真起一次会话、**真认一张图**：认得出来才算数。

        ⚠ 1.7.11（用户反馈 #2）：以前只把识别器**造出来**就看它的 `.说明` ——
          可 `说明` 要等第一次真识别（`_起()`）才会赋值，所以永远是空，
          界面就永远显示「没返回说明」。现在真的画一张图、真的认一遍。
        """
        try:
            import ocr, paths as _p
            原 = (_p.读配置() or {}).get('ocr设备')
            try:
                _p.写配置({**(_p.读配置() or {}), 'ocr设备': 'cuda'})
                if not ocr.就绪():
                    self.OCR说明.config(text='字幕模型还没下好 —— 先把模型下完再测。', fg='#a33')
                    return
                r = ocr.识别器()
                图 = _造试图()
                字, _框 = r.认(图)
                用 = str(getattr(r, '说明', '') or '').strip()
                认出 = str(字 or '').strip().replace(' ', '')
                真走显卡 = ('显卡' in 用) and ('起不来' not in 用) and ('没走显卡' not in 用)
                if 真走显卡:
                    self.OCR说明.config(text='✓ 显卡能用（%s）%s' % (用, ('，认出了「%s」' % 认出) if 认出 else ''),
                                       fg='#2f8f63')
                else:
                    self.OCR说明.config(
                        text='✗ 还是 CPU：%s%s' % (用 or '没返回说明',
                                                 ('（认出了「%s」）' % 认出) if 认出 else '（测试图也没认出来）'),
                        fg='#a33')
            finally:
                _p.写配置({**(_p.读配置() or {}), 'ocr设备': 原})
        except Exception as e:
            self.OCR说明.config(text='试跑出错：%s' % str(e)[:110], fg='#a33')
        self._刷OCR状态()

    def _下OCR显卡版(self):
        """点一下才下（跟模型一样，不塞安装包）。"""
        try:
            import ocrgpu
            if not hasattr(self, '_ocr下'):
                self._ocr下 = ocrgpu.下载器()
            if self._ocr下.开始():
                self.说.set('开始下显卡版推理库…（约 250MB）')
                self._盯OCR下载()
        except Exception as e:
            self.说.set('下载起不来：%s' % str(e)[:80])

    def _盯OCR下载(self):
        try:
            j = self._ocr下.进度()
        except Exception:
            return
        try:
            已, 总 = j.get('已下字节') or 0, j.get('总字节') or 0
            宽 = self.OCR进度条.winfo_width() or 400
            self.OCR进度条.coords(self.OCR进度件, 0, 0, int(宽 * (已 / 总 if 总 else 0)), 8)
            self.OCR说明.config(text=j.get('说') or '')
        except Exception:
            pass
        if j.get('进行中'):
            self.父.after(400, self._盯OCR下载)
        else:
            self._刷OCR状态()

    def _刷N卡状态(self):
        """按引擎的**真实**状态刷新第二栏：没装 / 装了没测 / 测过能用 / 测过不能用。"""
        try:
            import gpu引擎
        except Exception as e:
            try:
                self.N卡状.configure(text='加载失败：%s' % e)
            except Exception:
                pass
            return
        缺 = gpu引擎.缺什么()
        测 = gpu引擎.读自检()
        可用 = (not 缺) and bool(测 and 测.get('成'))
        try:
            self.N卡选.configure(state=('normal' if 可用 else 'disabled'),
                                 fg=(字深 if 可用 else 字次))
            # 「装」按钮：**永远能点**（AMD 的人也要能测下载）；正在下载时由 _点装N卡 改成「停」
            self.N卡钮.configure(state='normal', text='装 GPU 引擎')
            # 「测」按钮：文件没装齐就没意义
            self.N卡测钮.configure(state=('normal' if not 缺 else 'disabled'))
        except Exception:
            pass
        if 缺:
            文 = '还没装（缺 %d 个文件）' % len(缺)
        elif 测 and 测.get('成'):
            文 = '可以用（已试跑过）'
        elif 测:
            文 = '装了，但测不过'
        else:
            文 = '装了，还没测'
        try:
            self.N卡状.configure(text=文, fg=('#2f8f63' if 可用 else 字次))
        except Exception:
            pass
        # 配置里是 cuda 但现在已经用不了 → 退回 cpu，免得每次开麦都白试一遍
        if not 可用 and paths.当前设备() == 'cuda':
            self._存设备('cpu')
            try:
                self.设备选.set('cpu')
            except Exception:
                pass

    def _选N卡(self):
        """选了「用显卡跑」——**必须当场验证**，不能等到开麦才发现用不了。"""
        if str(self.设备选.get()) != 'cuda':
            self._存设备('cpu')
            try:
                self.说.set('改回 CPU 了')
            except Exception:
                pass
            return
        try:
            import gpu引擎
        except Exception as e:
            self.设备选.set('cpu')
            self.说.set('GPU 那套加载不了：%s' % e)
            return
        缺 = gpu引擎.缺什么()
        测 = gpu引擎.读自检()
        if 缺:
            self.设备选.set('cpu')
            self.说.set('显卡引擎还没装：先点「装 GPU 引擎」（还缺 %d 个文件）' % len(缺))
            return
        if not (测 and 测.get('成')):
            self.设备选.set('cpu')
            因 = (测 or {}).get('说') or '还没测过'
            self.说.set('引擎装了，但自检没过：%s' % str(因)[:60])
            return
        self._存设备('cuda')
        try:
            self.说.set('好了：以后识别走显卡。模型还是上面三档里选的那份（推荐选「大」那档）')
        except Exception:
            pass

    def _点装N卡(self):
        """下载 GPU 引擎（可不带 cuDNN/cuBLAS）。下完自动自检一次。"""
        try:
            import gpu引擎
        except Exception as e:
            self.说.set('GPU 那套加载不了：%s' % e)
            return
        if getattr(self, '_N卡在跑', False):
            try:
                self._N卡下载.停一下()
            except Exception:
                pass
            return
        self._N卡在跑 = True
        self._N卡停 = False
        try:
            self.N卡钮.configure(state='disabled', text='停')
        except Exception:
            pass
        只下引擎 = bool(self.已装CUDA.get())
        self._N卡下载 = gpu引擎.下载中()
        进度 = self._N卡下载
        self._N卡只下 = 只下引擎

        def 干活():
            try:
                成, 说 = gpu引擎.下载(只下引擎=只下引擎, 进度=进度)
            except Exception as e:
                成, 说 = False, '下载崩了：%s' % e
            self._N卡结果 = (成, 说)

        import threading
        线程 = threading.Thread(target=干活, daemon=True)
        线程.start()
        self.应用.根.after(300, lambda: self._刷N卡进度(线程))

    def _刷N卡进度(self, 线程):
        try:
            if 线程.is_alive():
                比, 说 = self._N卡下载.读()
                self.N卡进度.configure(text='%s（%d%%）' % (说, int(比 * 100)))
                self.应用.根.after(300, lambda: self._刷N卡进度(线程))
                return
        except Exception:
            pass
        self._N卡在跑 = False
        try:
            self.N卡钮.configure(state='normal', text='装 GPU 引擎')
        except Exception:
            pass
        成, 说 = getattr(self, '_N卡结果', (False, '不知道'))
        try:
            self.N卡进度.configure(text='')
        except Exception:
            pass
        if not 成:
            # ⚠ 1.6.6：失败原因**必须留在这一行上**。
            #   以前只写进 `self.说`（那是会不停被顶掉的状态行）→ 用户看到的就是「进度跳一下就没了」，
            #   什么原因都没留下。现在两个地方都写，并且指向日志。
            try:
                self.N卡进度.configure(text='没装成：%s' % str(说)[:120], fg=红)
            except Exception:
                pass
            try:
                self.说.set('没装成：%s（详细原因看「右键 → 打开日志文件夹 → 下载记录.log」）' % str(说)[:80])
            except Exception:
                pass
            self._刷N卡状态()
            return
        try:
            self.说.set('装好了，正在试跑一次（用显卡建识别器）…')
        except Exception:
            pass
        self._开始自检()

    def _开始自检(self):
        """拉一个子进程做自检（同一个 exe 带 --gpu-自检），再回来看结论。"""
        try:
            import gpu引擎, subprocess, sys as _sys
        except Exception as e:
            self.说.set('自检起不来：%s' % e)
            return
        try:
            if os.path.isfile(gpu引擎.自检结果路()):
                os.remove(gpu引擎.自检结果路())
        except Exception:
            pass
        参 = [gpu引擎.自检结果路()]
        旗 = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        try:
            子 = subprocess.Popen(gpu引擎.子进程命令('--gpu-自检') + 参,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  creationflags=旗)
        except Exception as e:
            self.说.set('自检起不来：%s' % e)
            return

        def 看():
            if 子.poll() is None:
                self.应用.根.after(500, 看)
                return
            测 = gpu引擎.读自检()
            self._刷N卡状态()
            if 测 and 测.get('成'):
                self.说.set('试跑通过：这台机器可以用显卡跑。要用的就把上面那行选上')
            else:
                因 = (测 or {}).get('说') or '自检没留下结论（可能缺 CUDA 运行库）'
                self.说.set('用不了显卡：%s' % str(因)[:120])
        self.应用.根.after(500, 看)

    # ---------- 2 连接 ----------
    def _建连接(self):
        框 = self._新页('连接')
        self._标题(框, '接到哪间会话')
        卡 = self._卡(框)
        self.端口 = self._输入(卡, '端口', str(self.配置.get('dsh_port', 8777)), 100)
        self.会话 = self._输入(卡, '会话 id', str(self.配置.get('session', '')), 240)
        self.回调 = self._输入(卡, '回话递回', str(self.配置.get('api_回调', '')), 240)
        tk.Label(卡, text='会话 id 可以留空：留空时由 DSH 那边绑定的会话决定。',
                 bg=淡卡, fg=字次, anchor='w', justify='left', wraplength=430,
                 font=('Microsoft YaHei UI', 8)).pack(fill='x')
        # ⭐ 0.1.3：改完离开输入框 / 按回车就存，不用再找保存按钮
        for 变 in (self.端口, self.会话, self.回调):
            try:
                变.trace_add('write', lambda *a: self._存连接_去抖())
            except Exception:
                pass

        卡2 = self._卡(框)
        tk.Label(卡2, text='回话接收', bg=淡卡, fg=字深, anchor='w',
                 font=('Microsoft YaHei UI', 字标, 'bold')).pack(fill='x')
        口 = getattr(self.应用, '回话口', None)
        开 = bool(口 and 口.状态.get('起没起'))
        址 = 口.地址() if 口 else ('http://127.0.0.1:%s/hands/reply' % (self.配置.get('回话端口') or 8778))
        tk.Label(卡2, text=('● 开着' if 开 else '○ 没开'), bg=淡卡,
                 fg=(绿 if 开 else 红), anchor='w', font=('Microsoft YaHei UI', 8)).pack(fill='x')
        tk.Label(卡2, text=址, bg=淡卡, fg=字次, anchor='w', justify='left', wraplength=430,
                 font=('Consolas', 8)).pack(fill='x', pady=(0, 4))
        tk.Button(卡2, text='用这个地址填进「回话递回」', command=self._填回话地址, bg='#cbdae5', fg=字深,
                  relief='flat', font=('Microsoft YaHei UI', 8), pady=2).pack(anchor='w')

        行 = tk.Frame(框, bg=淡底)
        行.pack(fill='x', pady=(4, 10))
        tk.Button(行, text='立即保存', command=self._保存配置, bg=蓝, fg='#ffffff', relief='flat',
                  font=('Microsoft YaHei UI', 字标), pady=4, padx=18).pack(side='left')
        tk.Label(行, text='　改动会自动保存，这个按钮只是兜底', bg=淡底, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')

    # ---------- 3 陪看 ----------
    def _建陪看(self):
        框 = self._新页('陪看')
        self._标题(框, '陪看')
        卡 = self._卡(框)
        self.字幕勾 = tk.BooleanVar(value=bool(self.配置.get('字幕送给大肥鱼', True)))
        self.麦克风勾 = tk.BooleanVar(value=bool(self.配置.get('陪看带麦克风', True)))
        tk.Checkbutton(卡, text='字幕也送给她', variable=self.字幕勾,
                       command=self._存陪看, bg=淡卡, fg=字深, activebackground=淡卡,
                       selectcolor=淡卡, anchor='w', font=('Microsoft YaHei UI', 字号)).pack(fill='x')
        # ⭐ 读字幕（OCR）用显卡：照「语音」页那块的写法，长得一样
        栏 = tk.Frame(卡, bg=淡卡)
        栏.pack(fill='x', pady=(12, 0))
        头 = tk.Frame(栏, bg='#e6f2e9')
        头.pack(fill='x')
        tk.Label(头, text='读字幕用显卡（N 卡；不用就一直是 CPU）', bg='#e6f2e9', fg=字深,
                 anchor='w', font=('Microsoft YaHei UI', 字号, 'bold')).pack(fill='x', padx=6, pady=3)
        tk.Label(栏, text='要单独下一个 GPU 推理库；下完自动试一次，通过了才用显卡。',
                 bg=淡卡, fg=字次, anchor='w', justify='left', wraplength=430,
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(3, 4))
        行卡 = tk.Frame(栏, bg=淡卡)
        行卡.pack(fill='x')
        # ⚠ 配置里写着 cuda、但这台根本没装显卡版（A 卡 / 没下）→ 直接弹回 CPU，
        #   不然会显示「勾着显卡但用不了」，看着像坏了。
        _初 = str(self.配置.get('ocr设备') or 'cpu')
        try:
            import ocr as _o
            if _初 == 'cuda' and not _o.有GPU运行时():
                _初 = 'cpu'
                c = dict(paths.读配置() or {})
                c['ocr设备'] = 'cpu'
                paths.写配置(c)
                self.配置['ocr设备'] = 'cpu'
        except Exception:
            pass
        self.OCR设备 = tk.StringVar(value=_初)
        for _值, _名 in (('cpu', 'CPU（默认，不占显卡）'), ('cuda', '用显卡跑（快、不吃 CPU）')):
            tk.Radiobutton(行卡, text=_名, value=_值, variable=self.OCR设备,
                           command=self._选OCR卡,
                           bg=淡卡, fg=字深, selectcolor=淡卡, activebackground=淡卡,
                           highlightthickness=0, anchor='w',
                           font=('Microsoft YaHei UI', 字号)).pack(side='left', padx=(0, 14))
        self.OCR状态 = tk.Label(行卡, text='', bg=淡卡, fg=字次, anchor='w',
                                font=('Microsoft YaHei UI', 8))
        self.OCR状态.pack(side='left', padx=(8, 0))
        行钮 = tk.Frame(栏, bg=淡卡)
        行钮.pack(fill='x', pady=(6, 0))
        self.OCR钮 = tk.Button(行钮, text='下载显卡版', command=self._下OCR显卡版,
                               bg='#cbdae5', fg=字深, relief='flat',
                               font=('Microsoft YaHei UI', 字号), pady=3, padx=10)
        self.OCR钮.pack(side='left')
        self.OCR测钮 = tk.Button(行钮, text='重新测一次', command=self._测OCR,
                                 bg='#e7eef4', fg=字深, relief='flat',
                                 font=('Microsoft YaHei UI', 8), pady=3, padx=8)
        self.OCR测钮.pack(side='left', padx=(6, 0))
        tk.Label(行钮, text='　要 NVIDIA 显卡；AMD / 核显选了也用不了', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.OCR进度条 = tk.Canvas(栏, height=8, bg='#d5e3ee', highlightthickness=0, bd=0)
        self.OCR进度条.pack(fill='x', pady=(6, 4))
        self.OCR进度件 = self.OCR进度条.create_rectangle(0, 0, 0, 8, fill=蓝, width=0)
        self.OCR说明 = tk.Label(栏, text='', bg=淡卡, fg=字次, anchor='w', justify='left',
                                wraplength=430, font=('Microsoft YaHei UI', 8))
        self.OCR说明.pack(fill='x')
        self._刷OCR状态()

        tk.Checkbutton(卡, text='开陪看时，顺手把电话（麦克风）也打开', variable=self.麦克风勾,
                       command=self._存陪看, bg=淡卡, fg=字深, activebackground=淡卡,
                       selectcolor=淡卡, anchor='w', font=('Microsoft YaHei UI', 字号)).pack(fill='x')
        行3 = tk.Frame(卡, bg=淡卡)
        行3.pack(fill='x', pady=(8, 0))
        tk.Label(行3, text='多久让她自己说一句', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.搭话秒 = tk.StringVar(value=str(self.配置.get('随机搭话秒', 600)))
        框2 = tk.Entry(行3, textvariable=self.搭话秒, width=6, bg='#ffffff', relief='flat',
                      font=('Microsoft YaHei UI', 字号), highlightthickness=1, highlightbackground=淡线)
        框2.pack(side='left', padx=(6, 4), ipady=2)
        tk.Label(行3, text='～', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left', padx=(0, 4))
        # ⭐ 0.3.9：只留这一个数 —— 下限～上限，随机。
        #   发图 和 自己开口 共用这一个区间，不再另设冷却/安静那几项。
        self.搭话上限 = tk.StringVar(value=str(self.配置.get('搭话最多秒') or 120))
        框2b = tk.Entry(行3, textvariable=self.搭话上限, width=6, bg='#ffffff', relief='flat',
                        font=('Microsoft YaHei UI', 字号), highlightthickness=1, highlightbackground=淡线)
        框2b.pack(side='left', padx=(0, 4), ipady=2)
        tk.Label(行3, text='秒之间随机', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.搭话提示 = tk.Label(行3, text='', bg=淡卡, fg='#2f8f63',
                              font=('Microsoft YaHei UI', 8))
        self.搭话提示.pack(side='left', padx=(8, 0))
        self._秒框接上(框2, self.搭话提示)
        self._秒框接上(框2b, self.搭话提示)

        # ⭐ 0.3.9：节奏只要一个数就够了 —— 「多久让它说一句」的区间。
        #   截图 和 自己开口 共用它（谁刚发过，下一次就在这个区间里重掷），
        #   「多久算安静」固定 8 秒，不进设置页（少一个看不懂的旋钮）。

        卡2 = self._卡(框)
        tk.Label(卡2, text='点那颗电视就能开始听：会自动挑「正在出声」的程序。',
                 bg=淡卡, fg=字次, anchor='w', justify='left', wraplength=430,
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(0, 2))

        # ---------- 陪看：时不时抽一帧给她看（0.3.0） ----------
        卡4 = self._卡(框)
        self.抽帧勾 = tk.BooleanVar(value=bool(self.配置.get('抽帧开')))
        tk.Checkbutton(卡4, text='时不时抽一帧给她看（带时间点和那会儿的台词）', variable=self.抽帧勾,
                       command=self._存陪看, bg=淡卡, fg=字深, activebackground=淡卡,
                       selectcolor=淡卡, anchor='w', font=('Microsoft YaHei UI', 字号)).pack(fill='x')
        行4 = tk.Frame(卡4, bg=淡卡)
        行4.pack(fill='x', pady=(6, 0))
        tk.Label(行4, text='大概多久抽一张', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.抽帧秒 = tk.StringVar(value=str(self.配置.get('抽帧秒', 45)))
        框4 = tk.Entry(行4, textvariable=self.抽帧秒, width=6, bg='#ffffff', relief='flat',
                      font=('Microsoft YaHei UI', 字号), highlightthickness=1, highlightbackground=淡线)
        框4.pack(side='left', padx=(6, 4), ipady=2)
        tk.Label(行4, text='秒（实际会随机早一点 / 晚一点）', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.抽帧提示 = tk.Label(行4, text='', bg=淡卡, fg='#2f8f63',
                              font=('Microsoft YaHei UI', 8))
        self.抽帧提示.pack(side='left', padx=(8, 0))
        self._秒框接上(框4, self.抽帧提示)
        tk.Label(卡4, text='画面在本地先压过再发（2K 一帧约 90KB），不会一帧一帧地刷。',
                 bg=淡卡, fg=字次, anchor='w', justify='left', wraplength=430,
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(4, 0))
        行5 = tk.Frame(卡4, bg=淡卡)
        行5.pack(fill='x', pady=(6, 0))
        tk.Button(行5, text='框一下只截哪一块', command=self._框抽帧, bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 字号), pady=3).pack(side='left')
        tk.Button(行5, text='整屏', command=self._清抽帧框, bg='#e7eef4', fg=字次, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=3).pack(side='left', padx=(6, 0))
        self.抽帧框说 = tk.Label(卡4, text='', bg=淡卡, fg=字次, anchor='w', justify='left',
                              wraplength=430, font=('Microsoft YaHei UI', 8))
        self.抽帧框说.pack(fill='x', pady=(4, 0))
        self._刷抽帧框说明()


        卡3 = self._卡(框)
        tk.Label(卡3, text='读屏幕上的字幕（比听声音准、也快）', bg=淡卡, fg=字深, anchor='w',
                 font=('Microsoft YaHei UI', 字号, 'bold')).pack(fill='x')
        tk.Label(卡3,
                 text='框一次**字幕那一行**（松手框就消失，不会一直挡在你屏幕上）。\n'
                      '之后陪看就优先读它：框里有字就用字幕，框里连续没字才退回听声音。',
                 bg=淡卡, fg=字次, anchor='w', justify='left', wraplength=430,
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(2, 6))
        行 = tk.Frame(卡3, bg=淡卡)
        行.pack(fill='x')
        tk.Button(行, text='框一下字幕', command=self._框字幕, bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 字号), pady=3).pack(side='left')
        tk.Button(行, text='不要字幕', command=self._清字幕框, bg='#e7eef4', fg=字次, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=3).pack(side='left', padx=(6, 0))
        self.字幕框说 = tk.Label(卡3, text='', bg=淡卡, fg=字次, anchor='w', justify='left',
                                wraplength=430, font=('Microsoft YaHei UI', 8))
        self.字幕框说.pack(fill='x', pady=(4, 0))
        self._刷字幕框说明()

    def _刷抽帧框说明(self):
        框 = list(self.配置.get('抽帧框') or [])
        try:
            if len(框) < 4:
                self.抽帧框说.configure(text='现在截整屏。想只截画面那一块，就点「框一下只截哪一块」。')
            else:
                self.抽帧框说.configure(text='只截这一块：(%d, %d)，%d × %d。想改就再框一次。'
                                        % (框[0], 框[1], 框[2], 框[3]))
        except Exception:
            pass

    def _框抽帧(self):
        try:
            import ocr
        except Exception as e:
            self.抽帧框说.configure(text='⚠ 加载框选失败：' + str(e)[:80])
            return
        根 = self.应用.根
        try:
            根.withdraw()
        except Exception:
            pass

        def 好了(框):
            c = dict(paths.读配置() or {})
            c['抽帧框'] = [int(v) for v in 框]
            if paths.写配置(c):
                self.应用.配置.update(c)
                self.配置.update(c)
            self._刷抽帧框说明()
            self.说.set('截图区域框好了：%d × %d' % (框[2], 框[3]))
            try:
                根.deiconify()
            except Exception:
                pass

        def 算了():
            try:
                根.deiconify()
            except Exception:
                pass

        根.after(120, lambda: ocr.开框选(根, 好了, 算了))

    def _清抽帧框(self):
        c = dict(paths.读配置() or {})
        c.pop('抽帧框', None)
        if paths.写配置(c):
            self.应用.配置.update(c)
            self.配置.update(c)
        self._刷抽帧框说明()
        self.说.set('截图改回整屏')


    def _刷字幕框说明(self):
        框 = list(self.配置.get('ocr_box') or [])
        try:
            import ocr
            模型齐 = ocr.就绪()
        except Exception:
            模型齐 = False
        if not 模型齐:
            self.字幕框说.configure(text='⚠ 少了 OCR 模型（应该在 %s 里）——「更准的字幕」暂时用不了，'
                                        '现在只能听声音。' % (os.path.join(paths.用户目录(), 'ocr')))
        elif len(框) < 4:
            self.字幕框说.configure(text='还没框 —— 现在只能听声音。点「框一下字幕」把字幕那一行框住。')
        else:
            self.字幕框说.configure(text='已框好：(%d, %d)，%d × %d。想重新框就再点一次。'
                                        % (框[0], 框[1], 框[2], 框[3]))

    def _框字幕(self):
        try:
            import ocr
        except Exception as e:
            self.字幕框说.configure(text='⚠ 加载 OCR 模块失败：' + str(e)[:80])
            return
        if not ocr.就绪():
            self.字幕框说.configure(text='⚠ 少了 OCR 模型，先装模型再框。')
            return
        根 = self.应用.根
        try:
            根.withdraw()          # 先把自己藏起来，别挡着要框的画面
        except Exception:
            pass

        def 框好了(框):
            c = dict(paths.读配置() or {})
            c['ocr_box'] = [int(v) for v in 框]
            c['ocr开'] = True
            if paths.写配置(c):
                self.应用.配置.update(c)
                self.配置.update(c)
            self._刷字幕框说明()
            self.说.set('字幕区框好了：%d × %d' % (框[2], 框[3]))
            try:
                根.deiconify()
            except Exception:
                pass

        def 算了():
            try:
                根.deiconify()
            except Exception:
                pass
            self.字幕框说.configure(text='这次没框。')

        # 延一点点再开遮罩，等主窗口真的收起来
        根.after(120, lambda: ocr.开框选(根, 框好了, 算了))

    def _清字幕框(self):
        c = dict(paths.读配置() or {})
        c['ocr开'] = False
        c.pop('ocr_box', None)
        if paths.写配置(c):
            self.应用.配置.update(c)
        self._刷字幕框说明()
        self.说.set('不用字幕了，只听话音')

    # ---------- 3.5 游戏（0.7.0：弹幕 + 弹幕框） ----------
    def _建游戏(self):
        框 = self._新页('游戏')
        self._标题(框, '游戏')
        卡 = self._卡(框)
        tk.Label(卡, text='点悬浮窗上那颗手柄，球就藏起来 —— 屏幕上只剩她的弹幕滑过去，'
                          '和右边那块会累积的弹幕框。双击弹幕框回球。',
                 bg=淡卡, fg=字次, anchor='w', justify='left', wraplength=430,
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(0, 6))

        self.弹幕勾 = tk.BooleanVar(value=bool(self.配置.get('弹幕开', True)))
        tk.Checkbutton(卡, text='她说的话变成弹幕，从屏幕上滑过去', variable=self.弹幕勾,
                       command=self._存游戏, bg=淡卡, fg=字深, activebackground=淡卡,
                       selectcolor=淡卡, anchor='w',
                       font=('Microsoft YaHei UI', 字号)).pack(fill='x')

        行速 = tk.Frame(卡, bg=淡卡)
        行速.pack(fill='x', pady=(6, 0))
        tk.Label(行速, text='滑完一屏要', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.弹幕速 = tk.StringVar(value=str(self.配置.get('弹幕速度秒') or 6))
        框速 = tk.Entry(行速, textvariable=self.弹幕速, width=4, bg='#ffffff', relief='flat',
                       font=('Microsoft YaHei UI', 字号), highlightthickness=1, highlightbackground=淡线)
        框速.pack(side='left', padx=6, ipady=2)
        tk.Label(行速, text='秒（越小越快）', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')

        行字 = tk.Frame(卡, bg=淡卡)
        行字.pack(fill='x', pady=(6, 0))
        tk.Label(行字, text='字多大', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.弹幕字 = tk.StringVar(value=str(self.配置.get('弹幕字号') or 26))
        框字 = tk.Entry(行字, textvariable=self.弹幕字, width=4, bg='#ffffff', relief='flat',
                       font=('Microsoft YaHei UI', 字号), highlightthickness=1, highlightbackground=淡线)
        框字.pack(side='left', padx=6, ipady=2)
        tk.Label(行字, text='像素，同屏最多', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.弹幕多 = tk.StringVar(value=str(self.配置.get('弹幕最多') or 10))
        框多 = tk.Entry(行字, textvariable=self.弹幕多, width=3, bg='#ffffff', relief='flat',
                       font=('Microsoft YaHei UI', 字号), highlightthickness=1, highlightbackground=淡线)
        框多.pack(side='left', padx=6, ipady=2)
        tk.Label(行字, text='条', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        # ⭐ 1.2.7：长句要连着飘，下一条什么时候出来自己调
        行接 = tk.Frame(卡, bg=淡卡)
        行接.pack(fill='x', pady=(6, 0))
        tk.Label(行接, text='下一条什么时候出来', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.弹幕接 = tk.StringVar(value=str(self.配置.get('弹幕接续') if self.配置.get('弹幕接续') is not None else 50))
        框接 = tk.Entry(行接, textvariable=self.弹幕接, width=4, bg='#ffffff', relief='flat',
                       font=('Microsoft YaHei UI', 字号), highlightthickness=1, highlightbackground=淡线)
        框接.pack(side='left', padx=6, ipady=2)
        tk.Label(行接, text='%　（上一条**还剩**这么多屏幕时放下一条：100 刚出来就叠下一条、50 到屏幕正中、20 只剩最后一段；默认 50）',
                 bg=淡卡, fg=字次, font=('Microsoft YaHei UI', 8)).pack(side='left')

        # ⭐ 0.9.2：打回车 / 点到别处就存，跟桌面那几项一样（以前只能点「存」）
        for 框们 in (框速, 框字, 框多, 框接):
            框们.bind('<Return>', lambda e: (self._存游戏(), 'break')[-1])
            框们.bind('<FocusOut>', lambda e: self._存游戏())

        # ⭐ 1.0.0：每秒画几帧
        行帧 = tk.Frame(卡, bg=淡卡)
        行帧.pack(fill='x', pady=(6, 0))
        tk.Label(行帧, text='每秒画', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.弹幕帧 = tk.StringVar(value='120 FPS' if int(self.配置.get('弹幕帧率') or 60) >= 100 else '60 FPS')
        菜帧 = tk.OptionMenu(行帧, self.弹幕帧, '60 FPS', '120 FPS',
                             command=lambda *_: self._存游戏())
        菜帧.configure(bg='#ffffff', fg=字深, relief='flat', highlightthickness=1,
                       highlightbackground=淡线, font=('Microsoft YaHei UI', 字号))
        菜帧.pack(side='left', padx=6)
        tk.Label(行帧, text='（120 更顺，但更费电）', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')

        # ⭐ 0.8.0
        行位2 = tk.Frame(卡, bg=淡卡)
        行位2.pack(fill='x', pady=(6, 0))
        tk.Label(行位2, text='飘在哪', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.弹幕位置 = tk.StringVar(value=str(self.配置.get('弹幕位置') or '全屏'))
        菜位 = tk.OptionMenu(行位2, self.弹幕位置, '全屏', '上半屏', '下半屏',
                             command=lambda *_: self._存游戏())
        菜位.configure(bg='#ffffff', fg=字深, relief='flat', highlightthickness=1,
                       highlightbackground=淡线, font=('Microsoft YaHei UI', 8))
        菜位.pack(side='left', padx=6)
        tk.Label(行位2, text='　字色', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.弹幕色块 = tk.Label(行位2, text='　　　', bg=str(self.配置.get('弹幕颜色') or '#ffffff'),
                              relief='flat')
        self.弹幕色块.pack(side='left', padx=(2, 2))
        tk.Button(行位2, text='选色', command=self._选弹幕色, bg='#e7eef4', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=1, padx=6).pack(side='left')
        tk.Label(行位2, text='　描边', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.弹幕边块 = tk.Label(行位2, text='　　　', bg=str(self.配置.get('弹幕描边') or '#28283c'),
                              relief='flat')
        self.弹幕边块.pack(side='left', padx=(2, 2))
        tk.Button(行位2, text='选色', command=self._选弹幕边色, bg='#e7eef4', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=1, padx=6).pack(side='left')

        行体 = tk.Frame(卡, bg=淡卡)
        行体.pack(fill='x', pady=(6, 0))
        tk.Label(行体, text='飘的字', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.弹幕字体 = tk.StringVar(value=str(self.配置.get('弹幕字体') or '站酷快乐体'))
        self.弹幕字体钮 = tk.Button(
            行体, text=self.弹幕字体.get(), relief='flat', bg='#e7eef4', fg=字深,
            highlightthickness=0, font=('Microsoft YaHei UI', 8), padx=6,
            command=lambda: self._选字体(self.弹幕字体.get(), self._定弹幕字体))
        self.弹幕字体钮.pack(side='left', padx=6)
        tk.Label(行体, text='　框里字号', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.框字号 = tk.StringVar(value=str(self.配置.get('框字号') or 20))
        框字号框 = tk.Entry(行体, textvariable=self.框字号, width=3, bg='#ffffff', relief='flat',
                          font=('Microsoft YaHei UI', 8), highlightthickness=1,
                          highlightbackground=淡线)
        框字号框.pack(side='left', padx=(2, 4), ipady=2)
        框字号框.bind('<Return>', lambda e: (self._存游戏(), 'break')[-1])
        框字号框.bind('<FocusOut>', lambda e: self._存游戏())
        self.框字体 = tk.StringVar(value=str(self.配置.get('框字体') or '站酷快乐体'))
        self.框字体钮 = tk.Button(
            行体, text=self.框字体.get(), relief='flat', bg='#e7eef4', fg=字深,
            highlightthickness=0, font=('Microsoft YaHei UI', 8), padx=6,
            command=lambda: self._选字体(self.框字体.get(), self._定框字体))
        self.框字体钮.pack(side='left', padx=(2, 4))

        卡2 = self._卡(框)
        self.弹幕框勾 = tk.BooleanVar(value=bool(self.配置.get('弹幕框开', True)))
        tk.Checkbutton(卡2, text='角上放一块弹幕框（累积最近几句，能拖）', variable=self.弹幕框勾,
                       command=self._存游戏, bg=淡卡, fg=字深, activebackground=淡卡,
                       selectcolor=淡卡, anchor='w',
                       font=('Microsoft YaHei UI', 字号)).pack(fill='x')
        行位 = tk.Frame(卡2, bg=淡卡)
        行位.pack(fill='x', pady=(6, 0))
        tk.Label(行位, text='放哪', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.框位置 = tk.StringVar(value=str(self.配置.get('弹幕框位置') or '右下'))
        菜 = tk.OptionMenu(行位, self.框位置, '左上', '右上', '左下', '右下', command=lambda *_: self._存游戏())
        菜.configure(bg='#ffffff', fg=字深, relief='flat', highlightthickness=1,
                     highlightbackground=淡线, font=('Microsoft YaHei UI', 字号))
        try:
            菜['menu'].configure(bg='#ffffff', fg=字深, font=('Microsoft YaHei UI', 字号))
        except Exception:
            pass
        菜.pack(side='left', padx=6)

        # ⭐ 1.6.8：框整体大小（百分比）—— 框和框里的字一起缩。
        #   跟上面「悬浮窗大小」用同一个样子（小一点 / 数字 / 大一点），别一处输入框一处按钮。
        行缩 = tk.Frame(卡2, bg=淡卡)
        行缩.pack(fill='x', pady=(6, 0))
        tk.Label(行缩, text='框大小', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left', padx=(0, 6))
        tk.Button(行缩, text='小一点', command=lambda: self._调框大小(-10), bg='#cbdae5', fg=字深,
                  relief='flat', font=('Microsoft YaHei UI', 字号), pady=2, padx=10).pack(side='left')
        self.框大小标签 = tk.Label(行缩, text=self._框大小文字(), bg=淡卡, fg=字次,
                                font=('Microsoft YaHei UI', 字号))
        self.框大小标签.pack(side='left', padx=6)
        tk.Button(行缩, text='大一点', command=lambda: self._调框大小(10), bg='#cbdae5', fg=字深,
                  relief='flat', font=('Microsoft YaHei UI', 字号), pady=2, padx=10).pack(side='left')

        # ⭐ 1.0.2：截图 —— 游戏模式自己截 / 一个键随时截
        卡拍 = self._卡(框)
        self.游戏截图勾 = tk.BooleanVar(value=bool(self.配置.get('游戏截图开', False)))
        tk.Checkbutton(卡拍, text='游戏模式里，隔一会儿自己截一张给她看', variable=self.游戏截图勾,
                       command=self._存截图, bg=淡卡, fg=字深, activebackground=淡卡,
                       selectcolor=淡卡, anchor='w',
                       font=('Microsoft YaHei UI', 字号)).pack(fill='x')
        行拍 = tk.Frame(卡拍, bg=淡卡)
        行拍.pack(fill='x', pady=(6, 0))
        tk.Label(行拍, text='每隔', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.截短 = tk.StringVar(value=str(int(self.配置.get('游戏截图最短秒') or 45)))
        框短 = tk.Entry(行拍, textvariable=self.截短, width=4, bg='#ffffff', relief='flat',
                        font=('Microsoft YaHei UI', 9), highlightthickness=1, highlightbackground=淡线)
        框短.pack(side='left', padx=(4, 2), ipady=2)
        tk.Label(行拍, text='～', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 9)).pack(side='left')
        self.截长 = tk.StringVar(value=str(int(self.配置.get('游戏截图最长秒') or 120)))
        框长 = tk.Entry(行拍, textvariable=self.截长, width=4, bg='#ffffff', relief='flat',
                        font=('Microsoft YaHei UI', 9), highlightthickness=1, highlightbackground=淡线)
        框长.pack(side='left', padx=(2, 4), ipady=2)
        tk.Label(行拍, text='秒随机', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        for 框们 in (框短, 框长):
            框们.bind('<Return>', lambda e: (self._存截图(), 'break')[-1])
            框们.bind('<FocusOut>', lambda e: self._存截图())
        行拍框 = tk.Frame(卡拍, bg=淡卡)
        行拍框.pack(fill='x', pady=(6, 0))
        tk.Button(行拍框, text='框一下只截哪块', command=lambda: self._框截图('游戏截图框'),
                  bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=8).pack(side='left')
        tk.Button(行拍框, text='整屏', command=lambda: self._清截图框('游戏截图框'),
                  bg='#e7eef4', fg=字次, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=8).pack(side='left', padx=(6, 0))
        self.拍框说 = tk.Label(卡拍, text='', bg=淡卡, fg=字次, anchor='w', justify='left',
                            font=('Microsoft YaHei UI', 8), wraplength=460)
        self.拍框说.pack(fill='x', pady=(4, 0))

        # ⭐ 1.3.4：锁定弹幕框位置（全屏打游戏时鼠标到处划，框会被拖走）
        卡锁 = self._卡(框)
        self.框锁勾 = tk.BooleanVar(value=bool(self.配置.get('框锁定', False)))
        # ⭐ 1.6.10：游戏模式这三个键**改成「录一个键」**，不再让人手打。
        #   手打那种写法（`Alt+G`）一是容易写错、二是写错了当场看不出来，
        #   而这三个键是游戏模式里**唯一的出路**（框锁着 = 鼠标穿透，点不到它），
        #   所以跟「按住说话」那边统一成录制方式：点按钮 → 按你想要的键 → 记下。
        #   支持单击（F9）、也支持按住 Ctrl / Alt / Shift 再按一个键（Ctrl+Alt+G）。
        键行 = tk.Frame(卡锁, bg=淡卡)
        键行.pack(fill='x', pady=(4, 0))
        tk.Label(键行, text='退出游戏模式', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        tk.Button(键行, text='录一个键', command=lambda: self._录组合键('游戏退出键', '退键名', '退出游戏模式'),
                  bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=8).pack(side='left', padx=(6, 4))
        self.退键名 = tk.Label(键行, text=self._组合键名('游戏退出键'), bg=淡卡, fg=字深,
                             font=('Microsoft YaHei UI', 字号))
        self.退键名.pack(side='left', padx=(0, 16))

        tk.Label(键行, text='锁/解锁弹幕框', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        tk.Button(键行, text='录一个键', command=lambda: self._录组合键('游戏锁键', '锁键名', '锁/解锁弹幕框'),
                  bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=8).pack(side='left', padx=(6, 4))
        self.锁键名 = tk.Label(键行, text=self._组合键名('游戏锁键'), bg=淡卡, fg=字深,
                             font=('Microsoft YaHei UI', 字号))
        self.锁键名.pack(side='left')

        键行2 = tk.Frame(卡锁, bg=淡卡)
        键行2.pack(fill='x', pady=(4, 0))
        tk.Label(键行2, text='清空待发截图', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        tk.Button(键行2, text='录一个键', command=lambda: self._录组合键('游戏清键', '清键名', '清空待发截图'),
                  bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=8).pack(side='left', padx=(6, 4))
        self.清键名 = tk.Label(键行2, text=self._组合键名('游戏清键'), bg=淡卡, fg=字深,
                             font=('Microsoft YaHei UI', 字号))
        self.清键名.pack(side='left', padx=(0, 12))

        键行3 = tk.Frame(卡锁, bg=淡卡)
        键行3.pack(fill='x', pady=(4, 0))
        tk.Label(键行3, text='立即截图（不录音）', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        tk.Button(键行3, text='录一个键', command=lambda: self._录组合键('游戏立即截图键', '截键名', '立即截图'),
                  bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=8).pack(side='left', padx=(6, 4))
        self.截键名 = tk.Label(键行3, text=self._组合键名('游戏立即截图键'), bg=淡卡, fg=字深,
                              font=('Microsoft YaHei UI', 字号))
        self.截键名.pack(side='left', padx=(0, 12))
        self.去重勾 = tk.BooleanVar(value=bool(self.配置.get('截图去重', True)))
        tk.Checkbutton(键行2, text='几乎一样的图不发', variable=self.去重勾,
                       command=self._存去重, bg=淡卡, fg=字深, activebackground=淡卡,
                       selectcolor=淡卡, font=('Microsoft YaHei UI', 字号)).pack(side='left')
        tk.Label(卡锁, text='「立即截图」只截一张、不碰麦克风、只在游戏模式里生效。',
                 bg=淡卡, fg=字次, anchor='w', justify='left', wraplength=460,
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(4, 0))
        # ⭐ 1.3.9：截图怎么送 —— 两档
        送行 = tk.Frame(卡锁, bg=淡卡)
        送行.pack(fill='x', pady=(6, 0))
        tk.Label(送行, text='截图怎么送：', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.送法 = tk.StringVar(value=str(self.配置.get('截图送法') or '每张'))
        for 文, 值 in (('每张都说一遍', '每张'), ('攒着，说话时一起看', '攒着')):
            tk.Radiobutton(送行, text=文, value=值, variable=self.送法, command=self._存截图送法,
                           bg=淡卡, fg=字深, activebackground=淡卡, selectcolor=淡卡,
                           font=('Microsoft YaHei UI', 字号)).pack(side='left', padx=(0, 10))
        # ⭐ 1.4.1：游戏模式也要能主动搭话（不然攒着的图没人看）
        搭行 = tk.Frame(卡锁, bg=淡卡)
        搭行.pack(fill='x', pady=(6, 0))
        tk.Label(搭行, text='她主动看一眼：每', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        # ⭐ 1.7.1：「每 N 分钟」改成「每 N 秒」——
        #   用分钟填不出 30 秒这种值（以前 int(分钟) 一截就变 0 = 不说），而且插件那边也是按秒算的。
        self.搭秒 = tk.StringVar(value=str(int(float(self.配置.get('游戏搭话秒') or 180))))
        tk.Entry(搭行, textvariable=self.搭秒, width=6, bg='#ffffff', fg=字深,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left', padx=(2, 2))
        tk.Label(搭行, text='秒一次（0 = 不说，最少 10 秒）', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        tk.Button(搭行, text='保存', command=self._存游戏搭话, bg='#cbdae5', fg=字深,
                  font=('Microsoft YaHei UI', 字号), relief='flat').pack(side='left', padx=(8, 0))
        tk.Label(卡锁, text='⚠ 这个只在「截图送法 = 攒着」时生效 —— 「每张都说」那一档截图本来就叫醒她，'
                            '再叠一层会白花钱。',
                 bg=淡卡, fg=字次, anchor='w', justify='left',
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(2, 0))
        tk.Label(卡锁, text='攒着：截图一直留着（不删）、不叫醒她；你一说话（或她主动看一眼）时全部带过去，'
                            '不是刚截的会标「几分钟前」。',
                 bg=淡卡, fg=字次, anchor='w', justify='left',
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(2, 0))
        tk.Checkbutton(卡锁, text='锁住弹幕框的位置（锁住后鼠标直接穿过去）',
                       variable=self.框锁勾, command=self._存框锁, bg=淡卡, fg=字深,
                       activebackground=淡卡, selectcolor=淡卡, anchor='w',
                       font=('Microsoft YaHei UI', 字号)).pack(fill='x')

        卡3 = self._卡(框)
        tk.Button(卡3, text='现在就进游戏模式', command=self._试游戏, bg='#cbdae5', fg=字深,
                  relief='flat', font=('Microsoft YaHei UI', 字号), pady=3, padx=12).pack(side='left')
        tk.Label(卡3, text='　', bg=淡卡).pack(side='left')
        tk.Button(卡3, text='试一条弹幕', command=self._试弹幕, bg='#cbdae5', fg=字深,
                  relief='flat', font=('Microsoft YaHei UI', 8), pady=2, padx=8).pack(side='left')
        tk.Label(卡3, text='　（塞一条「这是一条弹幕」看效果；双击弹幕框就回球）', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')

        # ⭐ 1.1.3：游戏模式里也要能说话
        卡麦 = self._卡(框)
        self.游戏麦勾 = tk.BooleanVar(value=bool(self.配置.get('游戏开麦克风', False)))
        tk.Checkbutton(卡麦, text='进游戏模式也开着麦克风（游戏里说话也发得出去）',
                       variable=self.游戏麦勾, command=self._存游戏麦, bg=淡卡, fg=字深,
                       activebackground=淡卡, selectcolor=淡卡, anchor='w',
                       font=('Microsoft YaHei UI', 字号)).pack(fill='x')
        tk.Label(卡麦, text='不开也行：按住说话那个键哪个模式都能用。', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(4, 0))

    def _存游戏麦(self):
        c = dict(paths.读配置() or {})
        c['游戏开麦克风'] = bool(self.游戏麦勾.get())
        if paths.写配置(c):
            self.应用.配置.update(c)
            self.配置.update(c)
            self.说.set('游戏模式里的麦克风：' + ('开' if c['游戏开麦克风'] else '关'))

    def _定弹幕字体(self, 名):
        self.弹幕字体.set(名 or '站酷快乐体')
        try:
            self.弹幕字体钮.configure(text=self.弹幕字体.get())
        except Exception:
            pass
        self._存游戏()

    def _定框字体(self, 名):
        self.框字体.set(名 or '站酷快乐体')
        try:
            self.框字体钮.configure(text=self.框字体.get())
        except Exception:
            pass
        self._存游戏()

    def _选色到(self, 键, 块, 默认):
        try:
            from tkinter import colorchooser
            选 = colorchooser.askcolor(color=str(self.配置.get(键) or 默认), parent=self.框)[1]
        except Exception:
            选 = None
        if not 选:
            return
        c = dict(paths.读配置() or {})
        c[键] = 选
        try:
            if paths.写配置(c):
                self.应用.配置.update(c)
        except Exception:
            pass
        self.配置[键] = 选
        try:
            块.configure(bg=选)
        except Exception:
            pass
        self.说.set('颜色改好了（下次进游戏模式生效）')

    def _选弹幕色(self):
        self._选色到('弹幕颜色', self.弹幕色块, '#ffffff')

    def _选弹幕边色(self):
        self._选色到('弹幕描边', self.弹幕边块, '#28283c')

    def _存游戏(self):
        c = dict(paths.读配置() or {})
        c['弹幕开'] = bool(self.弹幕勾.get())
        c['弹幕框开'] = bool(self.弹幕框勾.get())
        c['弹幕框位置'] = str(self.框位置.get() or '右下')
        c['弹幕位置'] = str(self.弹幕位置.get() or '全屏')
        c['弹幕字体'] = str(self.弹幕字体.get() or '站酷快乐体')
        c['框字体'] = str(self.框字体.get() or '站酷快乐体')
        c['弹幕颜色'] = str(self.配置.get('弹幕颜色') or '#ffffff')
        c['弹幕描边'] = str(self.配置.get('弹幕描边') or '#28283c')
        c['弹幕帧率'] = 120 if str(self.弹幕帧.get()).startswith('120') else 60
        try:
            c['框字号'] = max(10, min(48, int(str(self.框字号.get()).strip() or 20)))
        except Exception:
            c['框字号'] = 20
        try:
            c['框大小'] = max(60, min(200, int(getattr(self, '_框大小值', 100) or 100)))
        except Exception:
            c['框大小'] = 100
        try:
            c['弹幕速度秒'] = max(1.0, min(30.0, float(str(self.弹幕速.get()).strip() or 6)))
        except Exception:
            c['弹幕速度秒'] = 6
        try:
            c['弹幕字号'] = max(12, min(72, int(str(self.弹幕字.get()).strip() or 26)))
        except Exception:
            c['弹幕字号'] = 26
        try:
            c['弹幕最多'] = max(1, min(30, int(str(self.弹幕多.get()).strip() or 10)))
        except Exception:
            c['弹幕最多'] = 10
        try:
            c['弹幕接续'] = max(0, min(100, int(float(str(self.弹幕接.get()).strip() or 50))))
        except Exception:
            c['弹幕接续'] = 50
        # ⭐ 1.1.5：什么都没改就别写、也别重建 —— 以前每敲一下就关掉旧框建个新框，
        #   设置页被抢焦点，一直闪，弹幕也跟着卡。
        # ⚠ 新增设置项一定要加进这个清单 —— 不在清单里的话，
        #   只改它会被判成「没改动」直接 return，界面上就是"调了没用"（框大小 1.6.8 就踩过）。
        要改 = {k: c.get(k) for k in ('弹幕开', '弹幕框开', '弹幕框位置', '弹幕位置', '弹幕字体',
                                     '框字体', '弹幕颜色', '弹幕描边', '弹幕帧率', '框字号',
                                     '弹幕速度秒', '弹幕字号', '弹幕最多', '弹幕接续', '框大小')}
        现在 = {k: self.应用.配置.get(k) for k in 要改}
        if 要改 == 现在:
            self.说.set('没改动')
            return
        try:
            落 = paths.写配置(c)
        except Exception:
            落 = False
        if 落:
            self.应用.配置.update(c)
            self.说.set('存好了')
            # ⭐ 0.9.2：正在游戏模式里就**当场**按新的来（以前是退出再进，字号改了像没反应）
            try:
                if getattr(self.应用, '游戏模式', False):
                    节 = getattr(self.应用, '_游戏设置变了', None)
                    if callable(节):
                        节()
                    self.说.set('存好了（弹幕按新的来了：字号 %s）' % c.get('弹幕字号'))
            except Exception as e:
                self.说.set('存好了，但游戏模式没跟上：%s' % e)
        else:
            self.说.set('没存上 —— 看看配置目录能不能写')

    def _存去重(self):
        c = dict(paths.读配置() or {})
        c['截图去重'] = bool(self.去重勾.get())
        if paths.写配置(c):
            self.应用.配置.update(c)
            self.配置.update(c)
            self.说.set('截图去重：' + ('开着（几乎一样就跳过）' if c['截图去重'] else '关掉了'))

    def _存游戏搭话(self):
        try:
            秒 = int(float(self.搭秒.get() or 0))
        except Exception:
            self.说.set('这里要填数字（秒；0 = 不说）')
            return
        秒 = max(0, min(14400, 秒))
        if 0 < 秒 < 10:
            秒 = 10          # 太短没意义，还会一直叫醒她
        c = dict(paths.读配置() or {})
        c['游戏搭话秒'] = 秒
        if paths.写配置(c):
            self.应用.配置.update(c)
            self.配置.update(c)
            self.说.set('游戏模式：' + ('不说' if 秒 <= 0 else ('每 %d 秒主动看一眼' % 秒)))
            # ⭐ 1.7.1：**正在游戏模式里就当场告诉插件新值** ——
            #   以前这个值只在「进/出游戏模式」时发，而且压根没发过，改了等于没改。
            try:
                if getattr(self.应用, '游戏模式', False):
                    self.应用._报游戏模式(True)
            except Exception:
                pass

    def _存截图送法(self):
        v = '攒着' if str(self.送法.get()) == '攒着' else '每张'
        c = dict(paths.读配置() or {})
        c['截图送法'] = v
        if paths.写配置(c):
            self.应用.配置.update(c)
            self.配置.update(c)
            self.说.set('截图：' + ('攒着，说话时一起看' if v == '攒着' else '每张都说一遍'))

    def _存组合键(self):
        """⚠ 1.6.10：这三个键改成「录一个键」了（见 _录组合键），本方法只留给旧调用兜底。

        它以前是读三个输入框再存的；输入框已经删了，所以这里改成**什么都不做**，
        免得别处误调时去访问不存在的 self.退键 直接崩。
        """
        try:
            self.说.set('这几个键改成点「录一个键」直接按了')
        except Exception:
            pass

    def _存框锁(self):
        c = dict(paths.读配置() or {})
        c['框锁定'] = bool(self.框锁勾.get())
        if paths.写配置(c):
            self.应用.配置.update(c)
            self.配置.update(c)
            # 正在游戏模式里就当场生效
            try:
                if getattr(self.应用, '弹幕框', None):
                    self.应用.弹幕框.设锁定(bool(c['框锁定']))
                    self.应用.弹幕框._重画()
            except Exception:
                pass
            self.说.set('弹幕框位置：' + ('锁住了' if c['框锁定'] else '可以拖了'))

    def _试游戏(self):
        try:
            self.应用._进游戏模式()
            self.说.set('进了游戏模式 —— 双击弹幕框就回来')
        except Exception as e:
            self.说.set('没进去：%s' % e)

    def _试弹幕(self):
        try:
            试 = getattr(self.应用, '_试弹幕', None)
            self.说.set(试() if callable(试) else '先点手柄进游戏模式')
        except Exception as e:
            self.说.set('塞不进去：%s' % e)

    # ---------- 4 全局（气泡、截图、悬浮窗、开机）----------
    def _存置顶(self):
        """设置窗要不要一直压在最上面（反馈 #3）。"""
        try:
            c = dict(paths.读配置() or {})
            c['设置窗置顶'] = bool(self.置顶勾.get())
            if paths.写配置(c):
                self.应用.配置.update(c)
                self.配置.update(c)
                面板 = getattr(self.应用, '面板', None)
                if 面板 is not None:
                    try:
                        面板.attributes('-topmost', c['设置窗置顶'])
                    except Exception:
                        pass
                self.说.set('设置窗：%s' % ('一直最前面' if c['设置窗置顶'] else '不再强制置顶'))
        except Exception as e:
            self.说.set('置顶没改成功：%s' % e)

    def _截图尺寸说明(self):
        try:
            宽 = int((self.配置 or {}).get('截图宽', 1280) or 0)
            质 = int((self.配置 or {}).get('截图质', 75) or 75)
        except Exception:
            宽, 质 = 1280, 75
        if 宽 == 0:
            return '现在：原尺寸不压缩，质量 %d。2K/4K 屏的小字这样最清楚，但一张图会大不少。' % 质
        return '现在：压到 %dpx 宽，质量 %d。想要更清楚就把宽度填大一点，或者填 0 直接不压。' % (宽, 质)

    def _存截图尺寸(self):
        """截图宽度 / 质量 —— 全局那两项（所有截图共用）。

        宽度是三选一：1280 / 1920 / 0（不压缩）。
        """
        try:
            c = dict(paths.读配置() or {})
            宽 = int(self.截宽.get() or 0)
            c['截图宽'] = 宽 if 宽 in (1280, 1920) else 0
            try:
                c['截图质'] = max(50, min(100, int(str(self.截质.get()).strip() or 75)))
            except Exception:
                c['截图质'] = 75
            if paths.写配置(c):
                self.应用.配置.update(c)
                self.配置.update(c)
                try:
                    self.截尺寸说.configure(text=self._截图尺寸说明())
                except Exception:
                    pass
                self.说.set('截图大小：%s，质量 %d'
                          % ('不压缩（原尺寸）' if c['截图宽'] == 0 else '%d × %d' % (c['截图宽'], int(c['截图宽'] * 9 / 16)),
                             c['截图质']))
        except Exception as e:
            self.说.set('截图大小没存上：%s' % e)

    def _建全局(self):
        框 = self._新页('全局')
        self._标题(框, '全局')
        卡 = self._卡(框)
        行1 = tk.Frame(卡, bg=淡卡)
        行1.pack(fill='x')
        tk.Button(行1, text='放个桌面快捷方式', command=self._建快捷, bg='#cbdae5', fg=字深,
                  relief='flat', font=('Microsoft YaHei UI', 字号), pady=3).pack(side='left')
        self.开机勾 = tk.BooleanVar(value=bool(self.配置.get('开机启动')))
        tk.Checkbutton(行1, text='开机就浮出来', variable=self.开机勾, command=self._切开机,
                       bg=淡卡, fg=字深, activebackground=淡卡, selectcolor=淡卡,
                       font=('Microsoft YaHei UI', 字号)).pack(side='left', padx=(12, 0))

        # ⭐ 1.7.11（用户反馈 #3）：设置窗以前是**强制**置顶的，而且每 1.2 秒抬一次 ——
        #   用别的工具取消置顶，一两秒又被顶回去。给个开关，默认还是开着的。
        卡顶 = self._卡(框)
        self.置顶勾 = tk.BooleanVar(value=bool(self.配置.get('设置窗置顶', True)))
        tk.Checkbutton(卡顶, text='设置窗口一直在最前面（关掉它就能被别的窗口盖住）',
                       variable=self.置顶勾, command=self._存置顶,
                       bg=淡卡, fg=字深, activebackground=淡卡, selectcolor=淡卡, anchor='w',
                       font=('Microsoft YaHei UI', 字号)).pack(fill='x')

        # ⭐ 1.7.11：截图压多大 —— **所有截图都按这个来**
        #   （游戏自动截、快捷键截、按住说话附带的那张、陪看抽帧），所以放全局，不在游戏页。
        卡截 = self._卡(框)
        tk.Label(卡截, text='截图大小（所有截图都按这个来）', bg=淡卡, fg=字深, anchor='w',
                 font=('Microsoft YaHei UI', 字标, 'bold')).pack(fill='x')
        行截 = tk.Frame(卡截, bg=淡卡)
        行截.pack(fill='x', pady=(6, 0))
        现宽 = int(self.配置.get('截图宽', 1280) or 0)
        self.截宽 = tk.IntVar(value=(1920 if 现宽 == 1920 else (0 if 现宽 == 0 else 1280)))
        for 值, 名 in ((1280, '1280 × 720'), (1920, '1920 × 1080'), (0, '不压缩（原尺寸）')):
            tk.Radiobutton(行截, text=名, value=值, variable=self.截宽, command=self._存截图尺寸,
                           bg=淡卡, fg=字深, activebackground=淡卡, selectcolor=淡卡,
                           font=('Microsoft YaHei UI', 字号)).pack(side='left', padx=(0, 12))
        行截2 = tk.Frame(卡截, bg=淡卡)
        行截2.pack(fill='x', pady=(6, 0))
        tk.Label(行截2, text='质量', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.截质 = tk.StringVar(value=str(int(self.配置.get('截图质', 75))))
        框质 = tk.Entry(行截2, textvariable=self.截质, width=4, bg='#ffffff', relief='flat',
                        font=('Microsoft YaHei UI', 字号), highlightthickness=1, highlightbackground=淡线)
        框质.pack(side='left', padx=(6, 4), ipady=2)
        tk.Label(行截2, text='（50～100；糊就往上调，卡就往下调）', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.截尺寸说 = tk.Label(卡截, text=self._截图尺寸说明(), bg=淡卡, fg=字次, anchor='w',
                             justify='left', wraplength=460, font=('Microsoft YaHei UI', 8))
        self.截尺寸说.pack(fill='x', pady=(6, 0))
        框质.bind('<Return>', lambda e: (self._存截图尺寸(), 'break')[-1])
        框质.bind('<FocusOut>', lambda e: self._存截图尺寸())

        # ⭐ 屏幕缩放（远程放大过系统缩放时，鱼不会自己变大 → 这里能跟着走，也能手动调）
        卡2 = self._卡(框)
        tk.Label(卡2, text='悬浮窗大小', bg=淡卡, fg=字深, anchor='w',
                 font=('Microsoft YaHei UI', 字标, 'bold')).pack(fill='x')
        行2 = tk.Frame(卡2, bg=淡卡)
        行2.pack(fill='x', pady=(6, 0))
        tk.Button(行2, text='小一点', command=lambda: self._调大小(-0.1), bg='#cbdae5', fg=字深,
                  relief='flat', font=('Microsoft YaHei UI', 字号), pady=2, padx=10).pack(side='left')
        self.大小标签 = tk.Label(行2, text=self._大小文字(), bg=淡卡, fg=字次,
                              font=('Microsoft YaHei UI', 字号))
        self.大小标签.pack(side='left', padx=6)
        tk.Button(行2, text='大一点', command=lambda: self._调大小(0.1), bg='#cbdae5', fg=字深,
                  relief='flat', font=('Microsoft YaHei UI', 字号), pady=2, padx=10).pack(side='left')

        # ⭐ 2026-10-27：不装朗读桥 / TTS，也要能看见她说了什么 —— 冒个气泡
        卡3 = self._卡(框)
        self.气泡勾 = tk.BooleanVar(value=bool(self.配置.get('气泡开', True)))
        tk.Checkbutton(卡3, text='她说话时，在鱼旁边冒个气泡显示那句话', variable=self.气泡勾,
                       command=self._存气泡, bg=淡卡, fg=字深, activebackground=淡卡,
                       selectcolor=淡卡, anchor='w', font=('Microsoft YaHei UI', 字号)).pack(fill='x')
        行3 = tk.Frame(卡3, bg=淡卡)
        行3.pack(fill='x', pady=(6, 0))
        tk.Label(行3, text='显示', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.气泡秒 = tk.StringVar(value=str(self.配置.get('气泡秒') or 6))
        框3 = tk.Entry(行3, textvariable=self.气泡秒, width=5, bg='#ffffff', relief='flat',
                      font=('Microsoft YaHei UI', 字号), highlightthickness=1, highlightbackground=淡线)
        框3.pack(side='left', padx=(6, 4), ipady=2)
        tk.Label(行3, text='秒（到点自己淡掉；气泡不挡鼠标）', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.气泡提示 = tk.Label(行3, text='', bg=淡卡, fg='#2f8f63', font=('Microsoft YaHei UI', 8))
        self.气泡提示.pack(side='left', padx=(8, 0))
        框3.bind('<Return>', lambda e: (self._存气泡(), 'break')[-1])
        框3.bind('<FocusOut>', lambda e: self._存气泡())

        # ⭐ 0.9.2：话太长就分页，一页页翻完；最后一页停够上面那个秒数才淡掉
        行3b = tk.Frame(卡3, bg=淡卡)
        行3b.pack(fill='x', pady=(6, 0))
        tk.Label(行3b, text='话多的时候每页停', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        self.气泡换页 = tk.StringVar(value=str(self.配置.get('气泡换页秒') or 4))
        框3b = tk.Entry(行3b, textvariable=self.气泡换页, width=5, bg='#ffffff', relief='flat',
                        font=('Microsoft YaHei UI', 字号), highlightthickness=1, highlightbackground=淡线)
        框3b.pack(side='left', padx=(6, 4), ipady=2)
        tk.Label(行3b, text='秒（放不下就分页，一页页显示完才淡掉）', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        框3b.bind('<Return>', lambda e: (self._存气泡(), 'break')[-1])
        框3b.bind('<FocusOut>', lambda e: self._存气泡())

        行4 = tk.Frame(卡3, bg=淡卡)
        行4.pack(fill='x', pady=(8, 0))
        tk.Label(行4, text='字色', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.气泡字色 = tk.StringVar(value=str(self.配置.get('气泡字色') or '#1c3a52'))
        self.色块 = tk.Label(行4, text='    ', bg=self.气泡字色.get(), relief='flat',
                          font=('Microsoft YaHei UI', 8))
        self.色块.pack(side='left', padx=(4, 2))
        tk.Button(行4, text='选色', command=self._选字色, bg='#e7eef4', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), padx=8, pady=1).pack(side='left', padx=(0, 10))
        tk.Label(行4, text='描边', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.气泡描边 = tk.StringVar(value=str(self.配置.get('气泡描边', 2)))
        框5 = tk.Entry(行4, textvariable=self.气泡描边, width=4, bg='#ffffff', relief='flat',
                      font=('Microsoft YaHei UI', 9), highlightthickness=1, highlightbackground=淡线)
        框5.pack(side='left', padx=(4, 10), ipady=2)
        tk.Label(行4, text='字体', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.气泡字体 = tk.StringVar(value=str(self.配置.get('气泡字体') or '站酷快乐体'))
        self.气泡字体钮 = tk.Button(
            行4, text=self.气泡字体.get(), relief='flat', bg='#e7eef4', fg=字深,
            highlightthickness=0, font=('Microsoft YaHei UI', 8), padx=6,
            command=lambda: self._选字体(self.气泡字体.get(), self._定气泡字体))
        self.气泡字体钮.pack(side='left', padx=(4, 0))
        提示2 = tk.Label(行4, text='', bg=淡卡, fg='#2f8f63', font=('Microsoft YaHei UI', 8))
        提示2.pack(side='left', padx=(8, 0))
        # ⭐ 0.8.4：直接给个大小百分比，自己拖到合适
        行大 = tk.Frame(卡3, bg=淡卡)
        行大.pack(fill='x', pady=(6, 0))
        tk.Label(行大, text='气泡大小', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.气泡大小 = tk.StringVar(value=str(self.配置.get('气泡大小') or 85))
        框大 = tk.Entry(行大, textvariable=self.气泡大小, width=4, bg='#ffffff', relief='flat',
                       font=('Microsoft YaHei UI', 9), highlightthickness=1, highlightbackground=淡线)
        框大.pack(side='left', padx=(4, 4), ipady=2)
        tk.Label(行大, text='%（50～160，100 = 标准大小）', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        框大.bind('<Return>', lambda e: (self._存气泡(), 'break')[-1])
        框大.bind('<FocusOut>', lambda e: self._存气泡())
        框5.bind('<Return>', lambda e: (self._存气泡(), 'break')[-1])
        框5.bind('<FocusOut>', lambda e: self._存气泡())
        self.气泡字提示 = 提示2

        # ⭐ 1.1.0：气泡淡入淡出按帧率走
        行帧2 = tk.Frame(卡3, bg=淡卡)
        行帧2.pack(fill='x', pady=(6, 0))
        tk.Label(行帧2, text='每秒画', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.气泡帧 = tk.StringVar(value='120 FPS' if int(self.配置.get('气泡帧率') or 60) >= 100 else '60 FPS')
        菜帧2 = tk.OptionMenu(行帧2, self.气泡帧, '60 FPS', '120 FPS', command=lambda *_: self._存气泡())
        菜帧2.configure(bg='#ffffff', fg=字深, relief='flat', highlightthickness=1,
                        highlightbackground=淡线, font=('Microsoft YaHei UI', 8))
        菜帧2.pack(side='left', padx=6)
        tk.Label(行帧2, text='（冒出来和消失的顺滑度；120 更顺、更费电）', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')

        # ⭐ 2026-10-27：设置页里得能**打字试一下**，
        #   不然改完颜色/描边根本不知道长什么样，只能等真回话。
        行5 = tk.Frame(卡3, bg=淡卡)
        行5.pack(fill='x', pady=(8, 0))
        tk.Label(行5, text='试一句', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.气泡试文 = tk.StringVar(value='这一集她一直没说话，光是听着你念叨那道菜的做法。')
        框6 = tk.Entry(行5, textvariable=self.气泡试文, bg='#ffffff', relief='flat',
                      font=('Microsoft YaHei UI', 9), highlightthickness=1, highlightbackground=淡线)
        框6.pack(side='left', fill='x', expand=True, padx=(4, 6), ipady=3)
        框6.bind('<Return>', lambda e: (self._试气泡(), 'break')[-1])
        tk.Button(行5, text='试一下', command=self._试气泡, bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=3, padx=10).pack(side='left')

        # ⭐ 1.0.3：按住说话 —— 电话没开也行，松开就把这句（可能还有一张图）发过去
        卡热 = self._卡(框)
        tk.Label(卡热, text='录键的时候，键盘、鼠标侧键、鼠标中键都能录（建议用侧键；'
                            '左键会跟拖动打架，别用）',
                 bg=淡卡, fg=字次, anchor='w', justify='left', wraplength=520,
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(0, 2))
        tk.Label(卡热, text='⚠ 游戏里按键没反应？那多半是挂件权限不够 —— 退出挂件，'
                            '右键它「以管理员身份运行」再试。'
                            '（挂件默认是普通权限启动的：要读游戏里的按键，必须跟游戏一样是管理员）',
                 bg=淡卡, fg='#b06a2c', anchor='w', justify='left', wraplength=520,
                 font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(0, 4))
        tk.Label(卡热, text='按住说话（电话没开也能用）', bg=淡卡, fg=字深, anchor='w',
                 font=('Microsoft YaHei UI', 字号)).pack(fill='x')
        行键1 = tk.Frame(卡热, bg=淡卡)
        行键1.pack(fill='x', pady=(6, 0))
        tk.Button(行键1, text='录一个键', command=lambda: self._录键('按住说键', '按住说名', '键说1'),
                  bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=10).pack(side='left')
        self.键说1 = tk.Label(行键1, text=self._键名('按住说键', '按住说名'), bg=淡卡, fg=字次,
                             font=('Microsoft YaHei UI', 9))
        self.键说1.pack(side='left', padx=(8, 0))
        tk.Label(行键1, text='　只说话，不带图', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        行键2 = tk.Frame(卡热, bg=淡卡)
        行键2.pack(fill='x', pady=(6, 0))
        tk.Button(行键2, text='录一个键', command=lambda: self._录键('按住说图键', '按住说图名', '键说2'),
                  bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=10).pack(side='left')
        self.键说2 = tk.Label(行键2, text=self._键名('按住说图键', '按住说图名'), bg=淡卡, fg=字次,
                             font=('Microsoft YaHei UI', 9))
        self.键说2.pack(side='left', padx=(8, 0))
        tk.Label(行键2, text='　说话 + 顺手截一张屏', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        # ⭐ 1.6.3（issue #2）：「按一下」就开 / 关电话模式（跟上面那两个「按住」不一样，是一按一换）
        行键3 = tk.Frame(卡热, bg=淡卡)
        行键3.pack(fill='x', pady=(6, 0))
        tk.Button(行键3, text='录一个键', command=lambda: self._录键('电话开关键', '电话开关名', '键电话',
                                                                '记下了：以后按一下「%s」就开 / 关电话模式'),
                  bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=10).pack(side='left')
        self.键电话 = tk.Label(行键3, text=self._键名('电话开关键', '电话开关名'), bg=淡卡, fg=字次,
                              font=('Microsoft YaHei UI', 9))
        self.键电话.pack(side='left', padx=(8, 0))
        tk.Label(行键3, text='　按一下：开 / 关电话模式', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        # ⭐ 1.8.6（issue #15）：陪看也挂一个「按一下开 / 关」的键（默认不绑，想用的人自己录）
        行键4 = tk.Frame(卡热, bg=淡卡)
        行键4.pack(fill='x', pady=(6, 0))
        tk.Button(行键4, text='录一个键', command=lambda: self._录键('陪看开关键', '陪看开关名', '键陪看',
                                                                '记下了：以后按一下「%s」就开 / 关陪看'),
                  bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=10).pack(side='left')
        self.键陪看 = tk.Label(行键4, text=self._键名('陪看开关键', '陪看开关名'), bg=淡卡, fg=字次,
                               font=('Microsoft YaHei UI', 9))
        self.键陪看.pack(side='left', padx=(8, 0))
        tk.Label(行键4, text='　按一下：开 / 关陪看', bg=淡卡, fg=字次,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        行热框 = tk.Frame(卡热, bg=淡卡)
        行热框.pack(fill='x', pady=(6, 0))
        tk.Button(行热框, text='带图时只截哪块', command=lambda: self._框截图('热键截图框'),
                  bg='#e7eef4', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=8).pack(side='left')
        tk.Button(行热框, text='整屏', command=lambda: self._清截图框('热键截图框'),
                  bg='#e7eef4', fg=字次, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=8).pack(side='left', padx=(6, 0))
        tk.Button(行热框, text='现在截一张试试', command=self._试截图,
                  bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 8), pady=2, padx=10).pack(side='left', padx=(10, 0))
        self.热框说 = tk.Label(卡热, text='', bg=淡卡, fg=字次, anchor='w', justify='left',
                            font=('Microsoft YaHei UI', 8), wraplength=460)
        self.热框说.pack(fill='x', pady=(4, 0))

        self._刷截图说明()

    # ---------- 截图（1.0.2） ----------
    def _键名(self, 键项='按住说键', 名项='按住说名'):
        名 = str(self.配置.get(名项) or '').strip()
        键 = int(self.配置.get(键项) or 0)
        if 键 <= 0:
            return '还没设'
        # ⭐ 鼠标键单独说清楚（键码 1~6 在键盘上几乎用不到，光看数字看不懂）
        鼠标名 = {码: 标 for 码, 标 in self.鼠标键们}
        if 键 in 鼠标名:
            return '现在是：%s' % 鼠标名[键]
        return '现在是：%s（键码 %d）' % (名 or '—', 键)

    def _刷截图说明(self):
        for 键, 标签 in (('游戏截图框', getattr(self, '拍框说', None)),
                         ('热键截图框', getattr(self, '热框说', None))):
            if 标签 is None:
                continue
            try:
                框 = [int(v) for v in (self.配置.get(键) or [])]
            except Exception:
                框 = []
            if len(框) < 4:
                标签.configure(text='现在：整个屏幕')
            else:
                标签.configure(text='现在：只截 (%d, %d) 起 %d×%d 那块'
                                   % (框[0], 框[1], 框[2], 框[3]))

    def _存截图(self):
        c = dict(paths.读配置() or {})
        c['游戏截图开'] = bool(self.游戏截图勾.get())
        try:
            c['游戏截图最短秒'] = max(5, min(3600, int(str(self.截短.get()).strip() or 45)))
        except Exception:
            c['游戏截图最短秒'] = 45
        try:
            c['游戏截图最长秒'] = max(c['游戏截图最短秒'] + 1,
                                   min(7200, int(str(self.截长.get()).strip() or 120)))
        except Exception:
            c['游戏截图最长秒'] = 120
        # ⚠ 1.7.11：截图「宽度 / 质量」搬到全局页去了（所有截图共用），这里不再碰它们 ——
        #   以前在这儿读 self.截宽/截质，搬走以后那两个变量属于全局页，重复写会把用户的选择盖掉。
        if paths.写配置(c):
            self.应用.配置.update(c)
            self.配置.update(c)
            self.说.set('截图：%s，每隔 %d～%d 秒一张'
                      % ('开' if c['游戏截图开'] else '关', c['游戏截图最短秒'], c['游戏截图最长秒']))
            try:
                if getattr(self.应用, '游戏模式', False):
                    # ⚠ 1.1.7：改参数只是「换个间隔接着跑」，不能把「第一张先等 3 秒」重来
                    self.应用._开游戏截图(从头=False)
            except Exception:
                pass
        else:
            self.说.set('没存上 —— 看看配置目录能不能写')

    def _框截图(self, 键):
        try:
            import ocr
        except Exception as e:
            self.说.set('框选没起来：%s' % e)
            return

        def 完成(框):
            try:
                c = dict(paths.读配置() or {})
                c[键] = [int(v) for v in 框]
                if paths.写配置(c):
                    self.应用.配置.update(c)
                    self.配置.update(c)
                    self.说.set('框好了：%d×%d' % (框[2], 框[3]))
                    self._刷截图说明()
            except Exception as e:
                self.说.set('框好了但没存上：%s' % e)

        try:
            self.父.withdraw()
        except Exception:
            pass
        try:
            ocr.开框选(self.父, 完成)
        except Exception as e:
            self.说.set('框选取不了：%s' % e)
        try:
            self.父.after(300, self.父.deiconify)
        except Exception:
            pass

    def _清截图框(self, 键):
        c = dict(paths.读配置() or {})
        c.pop(键, None)
        if paths.写配置(c):
            self.应用.配置.update(c)
            self.配置.update(c)
            self.说.set('改成整个屏幕了')
            self._刷截图说明()

    # 鼠标那几个键的编号（Windows 的 VK 值，GetAsyncKeyState 直接认）
    鼠标键们 = ((0x01, '鼠标左键'), (0x02, '鼠标右键'), (0x04, '鼠标中键'),
              (0x05, '鼠标侧键1'), (0x06, '鼠标侧键2'))

    # ---------- 游戏模式那三个组合键：录，不手打 ----------
    def _组合键名(self, 键项):
        """这个键现在是什么（给人看的样子）。"""
        文 = str(self.配置.get(键项) or "").strip()
        return 文 or "（没设）"

    def _录组合键(self, 键项, 标签名, 说法):
        """录一个游戏模式用的键：单击、组合键、鼠标侧键都行。

        ⚠ 跟「按住说话」那个 _录键 不一样：那个存**键码**（给 GetAsyncKeyState 轮询），
          这里存**文字**（`Alt+G` / `F9` / `Ctrl+鼠标侧键1`），由 ball._解析组合键 解析。
        """
        窗 = tk.Toplevel(self.父)
        窗.title(说法)
        窗.configure(bg=淡底)
        窗.geometry("360x120")
        窗.attributes("-topmost", True)
        提示 = tk.Label(窗, text="按一下要用的键（键盘或鼠标侧键）", bg=淡底, fg=字深,
                      justify="center", font=("Microsoft YaHei UI", 13))
        提示.pack(expand=True)
        已收 = {"成": False, "轮": None}

        def 收(文):
            if 已收["成"]:
                return
            try:
                饰, 码 = self.应用._解析组合键(文)
            except Exception:
                饰, 码 = None, 0
            if not 码:
                提示.configure(text="这个键不行，换一个")
                return
            已收["成"] = True
            try:
                if 已收["轮"]:
                    self.父.after_cancel(已收["轮"])
            except Exception:
                pass
            c = dict(paths.读配置() or {})
            c[键项] = 文
            if paths.写配置(c):
                self.应用.配置.update(c)
                self.配置.update(c)
                try:
                    标 = getattr(self, 标签名, None)
                    if 标 is not None:
                        标.configure(text=self._组合键名(键项))
                except Exception:
                    pass
                self.说.set("%s：%s" % (说法, 文))
            else:
                # ⚠ 写失败必须说出来（以前这三项静默失败，用户以为存上了，重启就回退）
                self.说.set("没存上 —— 配置写不进去：" + paths.配置路径())
            try:
                窗.destroy()
            except Exception:
                pass

        def 现在的修饰():
            """鼠标事件里拿不到修饰键状态，直接问系统。"""
            import ctypes as _ct
            饰们 = []
            for 码, 文 in ((0x11, "Ctrl"), (0x12, "Alt"), (0x10, "Shift")):
                try:
                    if _ct.windll.user32.GetAsyncKeyState(码) & 0x8000:
                        饰们.append(文)
                except Exception:
                    pass
            return 饰们

        def 按键(e):
            名 = str(e.keysym or "")
            if 名 == "Escape":
                try:
                    窗.destroy()
                except Exception:
                    pass
                return
            if 名 in ("Control_L", "Control_R", "Alt_L", "Alt_R", "Shift_L", "Shift_R"):
                提示.configure(text="再按一下（现在只按住了修饰键）")
                return
            if len(名) == 1 and (名.isalpha() or 名.isdigit()):
                主 = 名.upper()
            elif 名.upper().startswith("F") and 名[1:].isdigit() and 1 <= int(名[1:]) <= 12:
                主 = 名.upper()
            else:
                提示.configure(text="这个键不行，换一个（字母 / 数字 / F1~F12）")
                return
            饰们 = []
            st = int(getattr(e, "state", 0) or 0)
            if st & 0x0004:
                饰们.append("Ctrl")
            if st & 0x0001:
                饰们.append("Shift")
            if st & 0x20000:
                饰们.append("Alt")
            收("+".join(饰们 + [主]))

        # Tk 收不到鼠标键，只能轮询（跟「按住说话」那边一个办法）
        def 看鼠标():
            if 已收["成"]:
                return
            try:
                if not 窗.winfo_exists():
                    return
            except Exception:
                return
            import ctypes as _ct
            if _ct.windll.user32.GetAsyncKeyState(0x1B) & 0x8000:
                try:
                    窗.destroy()
                except Exception:
                    pass
                return
            for 码, 名 in self.鼠标键们:
                if 码 in (0x01, 0x02):
                    continue      # 左右键留给正常的点按，不当热键录
                if _ct.windll.user32.GetAsyncKeyState(码) & 0x8000:
                    收("+".join(现在的修饰() + [名]))
                    return
            已收["轮"] = self.父.after(30, 看鼠标)

        窗.bind("<KeyPress>", 按键)
        窗.focus_force()
        已收["轮"] = self.父.after(30, 看鼠标)

    def _录键(self, 键项='按住说键', 名项='按住说名', 标签名='键说1', 说法='以后按住「%s」就能说话'):
        """录一个键：键盘走 Tk 的按键事件，**鼠标走轮询**（Tk 根本收不到鼠标键）。

        ⭐ 1.6.3（issue #2）：加 `说法` —— 「按住说话」和「按一下开/关电话」存完之后的提示不一样。
        """
        try:
            窗 = tk.Toplevel(self.父)
            窗.title('按一下你要用的键')
            窗.configure(bg=淡底)
            窗.geometry('380x160')
            窗.attributes('-topmost', True)
            提示 = tk.Label(窗, text='现在按一下你要用的键\n（键盘、鼠标侧键、中键都行；按 Esc 取消）',
                          bg=淡底, fg=字深, justify='center',
                          font=('Microsoft YaHei UI', 12))
            提示.pack(expand=True)
            已收 = {'成': False}

            def 存键(键, 名):
                if 已收['成']:
                    return
                已收['成'] = True
                c = dict(paths.读配置() or {})
                c[键项] = 键
                c[名项] = 名
                if paths.写配置(c):
                    self.应用.配置.update(c)
                    self.配置.update(c)
                    try:
                        标签 = getattr(self, 标签名, None)
                        if 标签 is not None:
                            标签.configure(text=self._键名(键项, 名项))
                    except Exception:
                        pass
                    self.说.set('记下了：' + (说法 % 名))
                try:
                    窗.destroy()
                except Exception:
                    pass

            def 看鼠标():
                if 已收['成']:
                    return
                try:
                    if not 窗.winfo_exists():
                        return
                except Exception:
                    return
                try:
                    import ctypes as _ct
                    if _ct.windll.user32.GetAsyncKeyState(0x1B) & 0x8000:   # Esc
                        try:
                            窗.destroy()
                        except Exception:
                            pass
                        return
                    for 码, 名 in self.鼠标键们:
                        if _ct.windll.user32.GetAsyncKeyState(码) & 0x8000:
                            存键(码, 名)
                            return
                except Exception:
                    pass
                try:
                    窗.after(30, 看鼠标)
                except Exception:
                    pass

            def 按(e):
                if str(e.keysym) == 'Escape':
                    try:
                        窗.destroy()
                    except Exception:
                        pass
                    return
                键 = int(getattr(e, 'keycode', 0) or 0)
                if 键 <= 0:
                    return
                存键(键, str(getattr(e, 'keysym', '') or ''))

            窗.bind('<KeyPress>', 按)
            提示.bind('<KeyPress>', 按)

            # ⚠ 一定要等窗真显示出来再抢焦点，不然按键落到别处（点了没反应就是这个）
            def 抢焦():
                try:
                    窗.lift()
                    窗.focus_force()
                    提示.focus_set()
                except Exception:
                    pass

            窗.after(120, 抢焦)
            窗.after(400, 抢焦)
            窗.after(60, 看鼠标)

            # ⭐ 1.7.11（用户反馈 #5）：中文输入法开着的时候，按键会被输入法吃掉，
            #   这个窗一个 KeyPress 都收不到 —— 用户会觉得「怎么按都设不上」，
            #   而且完全不知道为什么。这里 2.5 秒没收到键就换一句提示。
            def 催切换():
                if 已收['成']:
                    return
                try:
                    if not 窗.winfo_exists():
                        return
                except Exception:
                    return
                try:
                    提示.configure(text='按了没反应？\n先把输入法切到英文（Shift 或 Ctrl+空格）再按一次\n\nEsc 取消')
                except Exception:
                    pass

            窗.after(2500, 催切换)
        except Exception as e:
            self.说.set('录键没起来：%s' % e)

    def _试截图(self):
        try:
            import threading
            self.说.set('截一张看看…')
            threading.Thread(target=self.应用._截一张, args=('热键',), daemon=True).start()
        except Exception as e:
            self.说.set('截不了：%s' % e)

    def _选字色(self):
        try:
            from tkinter import colorchooser
            现在 = str(self.气泡字色.get() or '#1c3a52')
            选了 = colorchooser.askcolor(color=现在, title='气泡里的字用什么颜色')
            色 = (选了 or (None, None))[1]
            if 色:
                self.气泡字色.set(色.upper())
                try:
                    self.色块.configure(bg=色)
                except Exception:
                    pass
                self._存气泡()
        except Exception as e:
            self.说.set('选不了颜色：%s' % e)

    def _试气泡(self):
        """用现在填的这句、现在这些设置，直接把气泡弹出来看一眼。"""
        try:
            文 = str(self.气泡试文.get()).strip() or '（随便说一句试试）'
            self._存气泡()
            self.应用._冒气泡(文, 重建=True)
            self.说.set('试了一下：这句话会显示在鱼旁边的气泡里')
        except Exception as e:
            self.说.set('试不出来：%s' % e)

    def _定气泡字体(self, 名):
        self.气泡字体.set(名 or '站酷快乐体')
        try:
            self.气泡字体钮.configure(text=self.气泡字体.get())
        except Exception:
            pass
        self._存气泡()

    # ---------- 选字体（弹个小窗口，能打字筛） ----------
    def _选字体(self, 当前, 回调):
        try:
            import 字体表
            名字们 = ['站酷快乐体'] + 字体表.名字们()
        except Exception as e:
            try:
                self.说.set('字体表读不出来：%s' % e)
            except Exception:
                pass
            return
        窗 = tk.Toplevel(self.框)
        窗.title('选字体')
        窗.geometry('380x480')
        窗.configure(bg=淡底)
        try:
            窗.transient(self.框)
        except Exception:
            pass
        行 = tk.Frame(窗, bg=淡底)
        行.pack(fill='x', padx=10, pady=(10, 4))
        tk.Label(行, text='找', bg=淡底, fg=字次, font=('Microsoft YaHei UI', 字号)).pack(side='left')
        搜 = tk.StringVar(value='')
        框搜 = tk.Entry(行, textvariable=搜, bg='#ffffff', relief='flat',
                        font=('Microsoft YaHei UI', 字号), highlightthickness=1,
                        highlightbackground=淡线)
        框搜.pack(side='left', fill='x', expand=True, padx=(6, 0), ipady=3)
        列框 = tk.Frame(窗, bg=淡底)
        列框.pack(fill='both', expand=True, padx=10, pady=(4, 6))
        列 = tk.Listbox(列框, bg='#ffffff', fg=字深, relief='flat', highlightthickness=1,
                        highlightbackground=淡线, font=('Microsoft YaHei UI', 字号))
        # ⭐ 0.8.3：加竖滚动条 + 滚轮
        条 = tk.Scrollbar(列框, orient='vertical', command=列.yview)
        列.configure(yscrollcommand=条.set)
        条.pack(side='right', fill='y')
        列.pack(side='left', fill='both', expand=True)

        def 滚(e):
            try:
                列.yview_scroll(-1 * int(getattr(e, 'delta', 0) / 120), 'units')
            except Exception:
                pass

        列.bind('<MouseWheel>', 滚)
        窗.bind('<MouseWheel>', 滚)
        底 = tk.Frame(窗, bg=淡底)
        底.pack(fill='x', padx=10, pady=(0, 10))
        说明 = tk.Label(底, text='', bg=淡底, fg=字次, font=('Microsoft YaHei UI', 8))
        说明.pack(side='left')

        def 刷(*_):
            关键 = 搜.get().strip().lower()
            列.delete(0, 'end')
            for 名 in 名字们:
                if not 关键 or 关键 in 名.lower():
                    列.insert('end', 名)
            if 当前 in 名字们:
                try:
                    i = list(列.get(0, 'end')).index(当前)
                    列.selection_set(i)
                    列.see(i)
                except Exception:
                    pass
            说明.configure(text='共 %d 个' % 列.size())

        def 选了(*_):
            选 = 列.curselection()
            if not 选:
                return
            名 = 列.get(选[0])
            try:
                回调(名)
            except Exception:
                pass
            窗.destroy()

        搜.trace_add('write', 刷)
        列.bind('<Double-Button-1>', 选了)
        列.bind('<Return>', 选了)
        框搜.bind('<Return>', lambda e: (列.focus_set(), 选了(), 'break')[-1])
        tk.Button(底, text='用这个', command=选了, bg='#cbdae5', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 字号), pady=2, padx=10).pack(side='right')
        tk.Button(底, text='算了', command=窗.destroy, bg='#e7eef4', fg=字深, relief='flat',
                  font=('Microsoft YaHei UI', 字号), pady=2, padx=10).pack(side='right', padx=(0, 6))
        刷()
        框搜.focus_set()

    def _存气泡(self):
        c = dict(paths.读配置() or {})
        c['气泡开'] = bool(self.气泡勾.get())
        try:
            c['气泡字色'] = str(self.气泡字色.get()).strip() or '#1c3a52'
        except Exception:
            c['气泡字色'] = '#1c3a52'
        try:
            c['气泡描边'] = max(0, min(4, int(str(self.气泡描边.get()).strip() or 2)))
        except Exception:
            c['气泡描边'] = 2
        try:
            c['气泡字体'] = str(self.气泡字体.get()).strip() or '站酷快乐体'
        except Exception:
            c['气泡字体'] = '站酷快乐体'
        try:
            c['气泡秒'] = max(1, min(60, int(str(self.气泡秒.get()).strip() or 6)))
        except Exception:
            c['气泡秒'] = 6
        try:
            c['气泡大小'] = max(50, min(160, int(str(self.气泡大小.get()).strip() or 85)))
        except Exception:
            c['气泡大小'] = 85
        try:
            c['气泡换页秒'] = max(1, min(60, int(str(getattr(self, '气泡换页', None).get()).strip() or 4)))
        except Exception:
            c['气泡换页秒'] = 4
        try:
            c['气泡帧率'] = 120 if str(getattr(self, '气泡帧', None).get()).startswith('120') else 60
        except Exception:
            c['气泡帧率'] = 60
        if paths.写配置(c):
            self.应用.配置.update(c)
            self.配置.update(c)
            self.说.set('气泡：%s，显示 %d 秒，大小 %d%%'
                      % ('开' if c['气泡开'] else '关', c['气泡秒'], c['气泡大小']))
            try:
                self.应用.气泡 = None      # 颜色/描边/字体改了 → 下次按新设置重建
            except Exception:
                pass
            try:
                self.气泡提示.configure(text='已存 ✓')
                self.应用.根.after(1600, lambda: self.气泡提示.configure(text=''))
            except Exception:
                pass

    # ---------- 5 关于 ----------
    def _建关于(self):
        框 = self._新页('关于')
        self._标题(框, '关于')
        卡 = self._卡(框)
        tk.Label(卡, text='鱼搭子 v%s' % version.版本号, bg=淡卡, fg=字深, anchor='w',
                 font=('Microsoft YaHei UI', 字号)).pack(fill='x')
        tk.Label(卡, text='模型放这：' + paths.模型目录(), bg=淡卡, fg=字次, anchor='w',
                 justify='left', wraplength=430, font=('Microsoft YaHei UI', 8)).pack(fill='x')
        tk.Label(卡, text='配置放这：' + paths.配置路径(), bg=淡卡, fg=字次, anchor='w',
                 justify='left', wraplength=430, font=('Microsoft YaHei UI', 8)).pack(fill='x')
        tk.Label(卡, text='语音识别全在本机做，不录音、不上传。', bg=淡卡, fg=字次, anchor='w',
                 justify='left', wraplength=430, font=('Microsoft YaHei UI', 8)).pack(fill='x', pady=(6, 0))

    def _输入(self, 父, 名, 值, 宽):
        行 = tk.Frame(父, bg=淡卡)
        行.pack(fill='x', pady=2)
        tk.Label(行, text=名, bg=淡卡, fg=字次, width=8, anchor='w',
                 font=('Microsoft YaHei UI', 字号)).pack(side='left')
        变 = tk.StringVar(value=值)
        框 = tk.Entry(行, textvariable=变, width=0, bg='#ffffff', relief='flat',
                      font=('Microsoft YaHei UI', 字号), highlightthickness=1,
                      highlightbackground=淡线)
        框.pack(side='left', fill='x', expand=True, ipady=3)
        setattr(框, '_变', 变)
        return 变

    # ---------- 麦克风 ----------
    def _刷麦克风(self):
        # ⚠ 1.2.0：枚举音频设备能卡好几秒 —— 以前是在 Tk 主线程里直接调的，
        #   一打开设置页整个界面就僵住（游戏模式的弹幕框也跟着点不动）。
        #   现在先显示「正在找…」，枚举完了再回来填。
        try:
            self.麦说明.configure(text='正在找麦克风…', fg=字次)
        except Exception:
            pass

        def 找():
            try:
                import ear as 耳朵模块
                设备 = 耳朵模块.列输入设备()
            except Exception:
                设备 = []
            try:
                self.父.after(0, lambda: self._填麦克风(设备))
            except Exception:
                pass
        try:
            import threading
            threading.Thread(target=找, name='fishbuddy-mics', daemon=True).start()
        except Exception:
            self._填麦克风([])

    def _填麦克风(self, 设备):
        菜单 = self.麦框['menu']
        try:
            菜单.delete(0, 'end')
        except Exception:
            pass
        self.麦表 = {}
        菜单.add_command(label='（系统默认）', command=lambda: self._选麦克风(None, ''))

        现在号 = self.配置.get('mic_device')
        现在名 = str(self.配置.get('mic_device_name') or '')
        当前 = None
        for d in 设备:
            标签 = d['名字'] + ('　● 系统默认' if d['默认'] else '')
            self.麦表[标签] = d
            菜单.add_command(label=标签, command=lambda d=d: self._选麦克风(d['编号'], d['名字']))
            if 当前 is None:
                if 现在号 not in (None, '') and str(现在号) == str(d['编号']):
                    当前 = 标签
                elif 现在名 and d['名字'] == 现在名:
                    当前 = 标签
        self.麦选.set(当前 or '（系统默认）')

        if not 设备:
            self.麦说明.configure(text='这台机器没找到能录的麦克风 —— 电话开起来会报「麦克风打不开」。',
                                 fg=红)
            return
        用了 = 当前 or '（系统默认）'
        # ⭐ 1.2.9：这个数字是**这台机器上能录音的设备个数**（Windows 会把显示器音频、
        #   虚拟声卡、采集卡也算进来），不是「麦克风有几只」—— 措辞说清楚，别让人误会。
        提示 = ('现在用：' + 用了
                + '　（这台机器上能录音的设备共 %d 个，含显示器/虚拟声卡/采集卡；'
                  '换一台电脑会按那台重新数。换了要重新开一次电话才生效）' % len(设备))
        if 当前 is None and (现在号 not in (None, '') or 现在名):
            提示 = '原来选的那个麦克风不在了，先用系统默认。' + 提示
        self.麦说明.configure(text=提示, fg=字次)

    def _选麦克风(self, 编号, 名字):
        c = dict(paths.读配置() or {})
        c['mic_device'] = 编号
        c['mic_device_name'] = 名字 or ''
        if not paths.写配置(c):
            self.说.set('没存上 —— 看看配置目录有没有写权限：' + paths.配置路径())
            return
        self.应用.配置.update(c)
        self.配置.update(c)
        换 = getattr(self.应用, '换麦克风', None)
        if callable(换) and getattr(self.应用, '通话', False):
            说 = 换(编号, 名字 or '')
            self.说.set('麦克风换了：%s —— 电话已经重新打开（%s）' % (名字 or '系统默认', 说 or '好了'))
        else:
            self.说.set('麦克风换成：%s%s' % (名字 or '系统默认',
                                            '（下次开电话就用这个）' if not getattr(self.应用, '通话', False)
                                            else '（电话开着，挂断再点一次才换）'))
        self._刷麦克风()

    # ---------- 语音 ----------
    def _选模型(self, 档):
        """换一档模型：只写配置，不重下、也不打断正在听的。"""
        if hasattr(self, '模型选'):
            self.模型选.set(档)      # 单选钮点自己会先设上；程序里直接调这条也不会错位
        c = dict(self.配置)
        c['语音模型'] = 档
        if not paths.写配置(c):
            self.说.set('没存上 —— 看看配置目录有没有写权限：' + paths.配置路径())
            return
        self.配置.update({'语音模型': 档})
        self.应用.配置.update({'语音模型': 档})
        paths.补内置语音(档)
        self._刷语音状态()
        self.说.set('模型换成「%s」了 —— 陪看要点一下「开始听」、电话要挂断再打一次才用新的'
                    % paths.语音档们[档]['名'])

    def _刷语音状态(self):
        档 = self.模型选.get() if hasattr(self, '模型选') else paths.当前语音档()
        能用 = paths.可用档()
        这一档好了 = paths.档就绪(档)
        self.语音状态.configure(
            text=('● 已经装好了，电话和陪看都能用' if 能用 else '○ 还没装 —— 选一档，点下面按钮装'),
            fg=(绿 if 能用 else 字次))
        for 各档, 状 in getattr(self, '模型状态们', {}).items():
            好了 = paths.档就绪(各档)
            在用 = (各档 == 能用)
            状.configure(text=('✓ 已装' if 好了 else '没装') + ('（正在用这一档）' if 在用 else ''),
                        fg=(绿 if 好了 else 字次))
        项 = paths.语音档们.get(档) or {}
        self.语音说明.configure(
            text=('文件在 %s' % paths.档目录(档)) if 这一档好了
            else '只下这一档（%s）+ 词表；下完电话和陪看都能用，不用再下第二次。' % 项.get('名', ''))
        self.装钮.configure(text=('重新装这一档' if 这一档好了
                                  else '装这个模型（%s）' % 项.get('名', '')))

    def _点装(self):
        档 = self.模型选.get() if hasattr(self, '模型选') else paths.当前语音档()
        if getattr(self.下载, '档', '') != 档:
            self.下载 = models.一下载器(档)
        paths.补内置语音(档)
        if self.下载.开始():
            self.说.set('开始下载了，可以关掉这个设置页去看别的，进度会接着走')
        self._轮询()

    def _手装(self):
        """下不动的人可以自己下 model.onnx + tokens.txt，从这儿直接放进选中的那一档。

        ⚠ 1.5.10：镜像会 302 到 huggingface 的 CDN，有些网络一条路都走不通，
        与其让人对着「0.0/? MB」干等，不如给个明路。
        """
        from tkinter import filedialog
        档 = self.模型选.get() if hasattr(self, '模型选') else paths.当前语音档()
        目录 = paths.档目录(档)
        try:
            os.makedirs(目录, exist_ok=True)
        except Exception as e:
            self.说.set('建不了目录：%s' % e)
            return
        选们 = filedialog.askopenfilenames(
            title='选 model.onnx 和 tokens.txt（可以一次选两个）',
            filetypes=[('模型和词表', '*.onnx *.txt'), ('全部', '*.*')])
        if not 选们:
            return
        放 = 0
        for 路 in 选们:
            名 = os.path.basename(路).lower()
            目标名 = 'tokens.txt' if 名.endswith('.txt') else 'model.onnx'
            try:
                import shutil
                shutil.copyfile(路, os.path.join(目录, 目标名))
                放 += 1
            except Exception as e:
                self.说.set('拷不进去：%s' % e)
                return
        self._刷语音状态()
        self.说.set('放进「%s」这一档 %d 个文件 —— %s'
                    % (档, 放, '齐了，可以说话' if paths.档就绪(档) else '还差一个（模型和词表都要有）'))

    def _点停(self):
        self.下载.停()
        
        self.说.set('停下了；再点「装语音」会接着下（已经下的不浪费）')

    # ---------- 悬浮窗大小 ----------
    def _大小文字(self):
        try:
            径 = int(getattr(self.应用, '球径', 0) or 0)
        except Exception:
            径 = 0
        try:
            手动 = float(self.应用.配置.get('ui_scale') or 1.0)
        except Exception:
            手动 = 1.0
        try:
            屏幕 = int(round(float(getattr(self.应用, '显示缩放', 1.0) or 1.0) * 100))
        except Exception:
            屏幕 = 100
        return '%d px · %d%%' % (径, int(round(手动 * 100)))

    def _调大小(self, 增减):
        调 = getattr(self.应用, '调大小', None)
        if callable(调):
            try:
                self.说.set(调(增减))
            except Exception as e:
                self.说.set('没调成：%s' % e)
        self._刷大小()

    # ---------- 弹幕框大小 ----------
    def _框大小文字(self):
        值 = int(getattr(self, '_框大小值', None) or int(self.配置.get('框大小') or 100))
        return '%d%%' % 值

    def _调框大小(self, 增减):
        """框和框里的字一起缩 —— 跟「悬浮窗大小」一样，按 10% 一档走。"""
        值 = int(getattr(self, '_框大小值', None) or int(self.配置.get('框大小') or 100))
        值 = max(60, min(200, 值 + int(增减)))
        self._框大小值 = 值
        try:
            self.框大小标签.configure(text=self._框大小文字())
        except Exception:
            pass
        self._存游戏()

    def _跟系统(self):
        跟 = getattr(self.应用, '跟系统缩放', None)
        if callable(跟):
            try:
                self.说.set(跟())
            except Exception as e:
                self.说.set('没切成跟系统：%s' % e)
        self._刷大小()

    def _刷大小(self):
        try:
            self.大小标签.configure(text=self._大小文字())
        except Exception:
            pass

    # ⭐ 0.6.1：勾了「跟着系统缩放」才会乘屏幕缩放（默认不勾 = 纯像素）
    def _存跟随(self):
        c = dict(paths.读配置() or {})
        c['跟随系统缩放'] = bool(self.配置.get('跟随系统缩放'))   # 界面上不再给开关，保持原值
        try:
            落 = paths.写配置(c)
        except Exception:
            落 = False
        if 落:
            self.应用.配置.update(c)
            try:
                self.应用.重排()
            except Exception as e:
                self.说.set('重排没成：%s' % e)
        self._刷大小()

    # ---------- 配置 ----------
    def _存连接_去抖(self):
        """输入框变一下就排队存一次（600ms 内只存最后一次，别每敲一个字就写盘）。"""
        try:
            if getattr(self, '_存定时', None):
                try:
                    self.框.after_cancel(self._存定时)
                except Exception:
                    pass
            self._存定时 = self.框.after(600, self._保存配置静默)
        except Exception:
            pass

    def _保存配置静默(self):
        旧 = self.说.get()
        self._保存配置()
        if '存好了' in self.说.get():
            self.说.set('已经自动存好了')

    def _保存配置(self):
        c = dict(paths.读配置() or {})
        try:
            c['dsh_port'] = max(1024, min(65535, int(self.端口.get() or 8777)))
        except Exception:
            c['dsh_port'] = 8777
        c['session'] = str(self.会话.get() or '').strip()
        c['api_回调'] = str(self.回调.get() or '').strip()
        落 = paths.写配置(c)
        if 落:
            self.应用.配置.update(c)
            self.说.set('存好了')
        else:
            self.说.set('没存上 —— 看看配置目录有没有写权限：' + paths.配置路径())

    def _填回话地址(self):
        口 = getattr(self.应用, '回话口', None)
        址 = 口.地址() if 口 else ('http://127.0.0.1:%s/hands/reply' % (self.配置.get('回话端口') or 8778))
        self.回调.set(址)
        self._保存配置()
        self.说.set('填好了：这个地址也该填进 DSH 设置 → 鱼搭子 →「回话递回」，她那句话就会回到这个窗里。')

    # ---------- 秒数输入框：改了自动存、回车也存、旁边亮一下「已存」 ----------
    #   填完秒数按回车没反应、也没有保存按钮，
    #   得跟刷B站插件那样「改了就存，存完有个提示」。
    def _秒框接上(self, 框, 提示位):
        框.bind('<Return>', lambda e: (self._存陪看(), self._闪存好(提示位), 'break')[-1])
        框.bind('<FocusOut>', lambda e: self._存陪看())
        框.bind('<KeyRelease>', lambda e: self._排存(提示位))

    def _排存(self, 提示位, 存=None):
        """边打字边存太频繁，停手 0.6 秒再存一次。"""
        try:
            if getattr(self, '_存定时', None):
                self.应用.根.after_cancel(self._存定时)
        except Exception:
            pass
        try:
            self._存定时 = self.应用.根.after(
                600, lambda: ((存 or self._存陪看)(), self._闪存好(提示位)))
        except Exception:
            self._存定时 = None

    # ---------- 语音：安静几秒算一句（0.5.0） ----------
    def _存语音(self):
        """把「安静几秒算一句」存进配置；电话正开着就让主线程重开一次耳朵，立刻生效。"""
        c = dict(paths.读配置() or {})
        try:
            v = float(str(self.静音秒.get()).strip() or 2.0)
        except Exception:
            v = 2.0
        c['断句静音秒'] = max(0.4, min(8.0, round(v, 1)))
        # ⭐ 1.6.3（issue #2）：收音门限（音量百分比，0 = 不挡）
        try:
            门 = int(float(str(self.收音门限.get()).strip() or 0))
        except Exception:
            门 = 0
        c['收音门限'] = max(0, min(100, 门))
        try:
            落 = paths.写配置(c)
        except Exception:
            落 = False
        if 落:
            self.应用.配置.update(c)
            try:
                self.说.set('存好了：安静 %s 秒算一句' % c['断句静音秒']
                          + ('；收音门限 %d%%' % c['收音门限'] if c['收音门限'] else '；收音门限关着'))
            except Exception:
                pass
        # ⚠ 1.1.3：这里以前会发「换麦」→ 挂断再开通话。
        #   只是改「安静几秒算一句」，却把正在打电话的电话毙掉，重开还可能失败。
        #   现在只存数字（新值下一次开麦时生效），不动正在跑的电话。

    def _测音量(self):
        """⭐ 1.6.3：听两秒，量一下环境音量，给个建议的收音门限。

        ⚠⚠ 1.6.4 修（issue #4）：以前按**整段的最大值**建议 ×1.6，那个数**偏高好几档**：
          实测每块（64ms）峰值中位数 0.0001、最大 0.077，而「10 秒最大音量」报的是最大值 ——
          按它建议出来的门限，正常说话都会被挡掉。
        → 现在按**每块峰值的 90 分位**看，只取它的 40% 当门限（门限是「多小声算没说话」，
          本来就该落得比说话电平低一截）。
        """
        提示 = getattr(self, '测音量说', None)

        def 说(文, 色='#3f7a4f'):
            try:
                if 提示 is not None:
                    提示.configure(text=文, fg=色)
            except Exception:
                pass

        说('正在听两秒…（这会儿先别说话，量的是安静时的底噪）', 字次)
        try:
            self.应用.根.update_idletasks()
        except Exception:
            pass
        try:
            import numpy as np
            import sounddevice as sd
            设备 = self.配置.get('mic_device')
            # ⚠ 1.7.8：量音量也得按设备自己的采样率开。写死 16000 的时候，蓝牙耳机
            #   （只支持 44100/48000）一点下去就报 AUDCLNT_E_UNSUPPORTED_FORMAT，
            #   界面上看着像「麦克风被别的程序占着」。
            采样 = ear.设备默认率(sd, 设备, 16000)
            块 = int(1024 * 采样 / 16000) or 1024
            块们 = []
            with sd.InputStream(samplerate=采样, channels=1, dtype='float32',
                                device=设备, blocksize=块) as 流:
                for _ in range(max(1, int(采样 * 2 / 块))):
                    数据, _溢出 = 流.read(块)
                    块们.append(np.asarray(数据, dtype='float32').reshape(-1))
            if not 块们:
                raise RuntimeError('一块都没收到')
            峰们 = np.array([float(np.abs(x).max()) for x in 块们], dtype='float32')
        except Exception as e:
            说('量不了：%s（麦克风被别的程序占着？）' % e, 红)
            return
        底 = float(np.median(峰们))          # 安静时的底噪（中位数，个别杂音不算）
        高 = float(np.percentile(峰们, 90))  # 这 2 秒里较响的那一档
        建议 = int(max(1, min(30, round(高 * 100 * 0.4))))
        try:
            self.收音门限.set(str(建议))
        except Exception:
            pass
        self._存语音()
        self._闪存好(getattr(self, '门已存', None))
        说('底噪 %.2f%%、较响的 %.1f%% —— 建议填 %d（已经存好了）'
           % (底 * 100, 高 * 100, 建议))

    def _闪存好(self, 提示位):
        try:
            提示位.configure(text='已存 ✓')
            if getattr(self, '_闪定时', None):
                self.应用.根.after_cancel(self._闪定时)
        except Exception:
            return
        try:
            self._闪定时 = self.应用.根.after(1800, lambda: 提示位.configure(text=''))
        except Exception:
            pass

    def _存陪看(self):
        c = dict(paths.读配置() or {})
        c['字幕送给大肥鱼'] = bool(self.字幕勾.get())
        c['陪看带麦克风'] = bool(self.麦克风勾.get())
        try:
            c['随机搭话秒'] = max(0, min(14400, int(str(self.搭话秒.get()).strip() or 0)))
        except Exception:
            c['随机搭话秒'] = 0
        c.pop('随机搭话分钟', None)
        try:
            c['抽帧开'] = bool(self.抽帧勾.get())
        except Exception:
            pass
        try:
            c['抽帧秒'] = max(10, min(1800, int(str(self.抽帧秒.get()).strip() or 45)))
        except Exception:
            c['抽帧秒'] = 45
        # ⭐ 0.3.9：节奏只有一个区间（下限 = 随机搭话秒，上限 = 搭话最多秒）
        try:
            c['搭话最多秒'] = max(0, min(14400, int(str(self.搭话上限.get()).strip() or 120)))
        except Exception:
            c['搭话最多秒'] = 120
        if c['搭话最多秒'] and c['搭话最多秒'] < c['随机搭话秒']:
            c['搭话最多秒'] = c['随机搭话秒']
        # 「多久算安静」不进设置页了，固定 8 秒就够
        c.setdefault('安静秒', 8)
        if paths.写配置(c):
            self.应用.配置.update(c)
            self.说.set('存好了' + ('（陪看时它每 ' + str(c['随机搭话秒']) + ' 秒里找机会说一句）'
                                  if c['随机搭话秒'] else '（陪看时它只看不说）')
                        + ('（还会大概每 %s 秒抽一帧给她看）' % c.get('抽帧秒') if c.get('抽帧开') else ''))

    def _建快捷(self):
        目标 = sys.executable
        参数 = '' if getattr(sys, 'frozen', False) else '"%s"' % os.path.join(paths.程序目录(), 'ball.py')
        图标 = os.path.join(paths.资源目录(), 'assets', '鱼搭子.ico')
        ok, 哪 = 建桌面快捷方式('鱼搭子', 目标, 参数, 图标)
        self.说.set(('桌面上有了：' + 哪) if ok else ('没建出来：' + str(哪)))

    def _切开机(self):
        if self.开机勾.get():
            ok, 哪 = 放启动项('鱼搭子')
            self.说.set(('以后开机就浮出来了' if ok else ('没放成：' + str(哪))))
            if not ok:
                self.开机勾.set(False)
                return
        else:
            启动 = os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup', '鱼搭子.lnk')
            try:
                if os.path.exists(启动):
                    os.remove(启动)
                self.说.set('不再开机自启了')
            except Exception as e:
                self.说.set('删不掉：' + str(e))
                return
        c = dict(paths.读配置() or {})
        c['开机启动'] = bool(self.开机勾.get())
        paths.写配置(c)
        self.应用.配置.update(c)

    # ---------- 轮询 ----------
    def _轮询(self):
        try:
            p = self.下载.进度()
            总 = p.get('总字节') or 0
            已 = p.get('已下字节') or 0
            宽 = max(1, self.进度条.winfo_width())
            比 = 0 if not 总 else max(0.0, min(1.0, 已 / 总))
            self.进度条.coords(self.进度件, 0, 0, int(宽 * 比), 8)
            if p.get('进行中'):
                self.装钮.configure(state='disabled')
                self.停钮.configure(state='normal')
                兆 = lambda b: '%.1f' % (b / 1048576.0)
                速 = p.get('速度') or 0
                self.语音说明.configure(text='%s　%s/%s MB　%s MB/s' % (
                    p.get('说') or '下载中', 兆(已), 兆(总) if 总 else '?', '%.2f' % (速 / 1048576.0)))
            else:
                self.装钮.configure(state='normal')
                self.停钮.configure(state='disabled')
                if p.get('完成'):
                    self.说.set('语音装好了，去点电话试试')
                elif p.get('出错'):
                    self.说.set(p['出错'])
                self._刷语音状态()
        except Exception:
            pass
        try:
            self.框.after(400, self._轮询)
        except Exception:
            pass

    # ---------- 给外面用 ----------
    def 销毁(self):
        try:
            self.下载.停()
        except Exception:
            pass
        try:
            self.框.unbind_all('<MouseWheel>')
        except Exception:
            pass
        try:
            self.框.destroy()
        except Exception:
            pass
