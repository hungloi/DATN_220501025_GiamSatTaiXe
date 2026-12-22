"""Interactive Windows webcam assessment. Launch with TestWebcam60.cmd."""
from collections import deque
from training.eye_check import check, reading
import json
import os
import sys
import winsound
from datetime import datetime
from threading import Thread
from time import monotonic

import cv2
import numpy as np
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QPushButton, QVBoxLayout,
                               QHBoxLayout, QProgressBar, QMessageBox)
from app.config import ROOT, load_settings
from app.monitoring.face_analysis import FaceAnalysis
from app.monitoring.attention_tracker import AttentionTracker
from app.monitoring.event_processor import EventProcessor
from training.eye_trials import TAIL
from training import eye_trials, head_trials, combined_trials

BASE = ROOT / 'dist' / 'Webcam60'


def tone(high):
    def play():
        try:
            winsound.Beep(1100 if high else 540, 150 if high else 320)
        except RuntimeError:
            winsound.MessageBeep()
    Thread(target=play,daemon=True).start()


class Camera(QThread):
    frame = Signal(float, QImage, object, bool)
    error = Signal(str)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg

    def run(self):
        cap = cv2.VideoCapture(0)
        mesh = None
        try:
            if not cap.isOpened():
                raise RuntimeError("Không mở được webcam. Đóng ứng dụng khác đang dùng camera rồi mở lại.")
            cap.set(cv2.CAP_PROP_FPS,30)
            mesh = FaceAnalysis(self.cfg)
            while not self.isInterruptionRequested():
                ok, image = cap.read()
                t = monotonic()
                if not ok:
                    raise RuntimeError("Camera bị ngắt. Mở lại công cụ để tiếp tục.")
                h,w = image.shape[:2]
                if self.cfg['image_size'] <= 480 and max(w,h)>960:
                    k=960/max(w,h)
                    w,h=round(w*k),round(h*k)
                    image=cv2.resize(image,(w,h))
                gray=cv2.cvtColor(image[h//4:3*h//4,w//4:3*w//4],cv2.COLOR_BGR2GRAY)
                dark=bool(np.median(gray)<self.cfg['minimum_center_brightness'])
                face=None if dark else mesh.analyze(image)
                preview=cv2.flip(image,1)
                q=QImage(preview.data,w,h,preview.strides[0],QImage.Format_BGR888).copy()
                self.frame.emit(t,q,face,dark)
        except Exception as e:
            self.error.emit(str(e))
        finally:
            cap.release()
            if mesh is not None:
                mesh.close()


class Window(QWidget):
    def __init__(self, head=False, combined=False, turns=False):
        super().__init__()
        self.turns=turns
        combined=combined or turns
        self.combined=combined
        head=head or combined
        self.head=head
        self.mode=head_trials if head else eye_trials
        self.base=ROOT/'dist'/'HuongDauSau' if head else BASE
        self.kind='HeadTurn' if head else 'EyesClosed'
        self.reading=head_trials.reading if head else reading
        self.check=head_trials.check if head else check
        if combined:
            self.mode=combined_trials
            self.base=ROOT/'dist'/'NgapQuay60'
            self.reading=self.mode.reading
            self.check=self.mode.check
        if turns:
            from training import turn_trials
            self.mode=turn_trials
            self.base=ROOT/'dist'/'QuayLai30'
            self.reading=turn_trials.reading
            self.check=turn_trials.check
        self.total=len(self.mode.PLAN)
        self.cfg=load_settings()
        self.tracker=AttentionTracker(self.cfg)
        self.proc=EventProcessor(self.cfg['confirm_seconds'],self.cfg['release_seconds'])
        self.rows=[]
        self.repeats=0
        self.folder=self.base/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        self.phase='idle'
        self.last=0
        self.baseline=deque(maxlen=120)
        self.feedback=''
        self.ready=None
        self.camera=None
        self.setWindowTitle('Hướng đầu • Sau cải tiến • 60 lượt' if head else 'Webcam 60   •   Phiên 2 tự động')
        self.resize(820,670)
        self.setStyleSheet("""
        QWidget {background:#f5f6fc;color:#182440;font:16px 'Segoe UI'}
        QLabel#title {font:bold 26px 'Segoe UI'}
        QLabel#preview {background:#111d33;color:white;border-radius:14px}
        QPushButton {padding:10px 18px;border:1px solid #c9cfe0;border-radius:9px;background:white}
        QPushButton#go {background:#4642cb;color:white;font-weight:bold}
        QPushButton:disabled {color:#9499ad;background:#e1e6f2}
        QProgressBar {background:#dce2f4;border:none;border-radius:4px}
        QProgressBar::chunk {background:#4944ce;border-radius:4px}""")
        box=QVBoxLayout(self)
        box.setContentsMargins(24,18,24,18)
        self.info=QLabel()
        box.addWidget(self.info)
        self.bar=QProgressBar()
        self.bar.setRange(0,self.total)
        self.bar.setFixedHeight(8)
        self.bar.setTextVisible(False)
        box.addWidget(self.bar)
        self.title=QLabel()
        self.title.setObjectName('title')
        self.title.setAlignment(Qt.AlignCenter)
        box.addWidget(self.title)
        self.preview=QLabel('Chỉ thử khi ngồi tại bàn. Bật âm lượng và đóng ứng dụng đang dùng webcam.\n\n'
                            'Chỉ lưu số đo. Không ghi hình hoặc gửi Telegram.')
        self.preview.setObjectName('preview')
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(155)
        self.preview.setScaledContents(False)
        from PySide6.QtWidgets import QSizePolicy
        self.preview.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        box.addWidget(self.preview,1)
        self.status=QLabel()
        self.status.setAlignment(Qt.AlignCenter)
        box.addWidget(self.status)
        self.hint=QLabel()
        self.hint.setWordWrap(True)
        self.hint.setMinimumHeight(54)
        box.addWidget(self.hint)
        line=QHBoxLayout()
        box.addLayout(line)
        self.go=QPushButton('Mở webcam')
        self.go.setObjectName('go')
        self.go.clicked.connect(self.advance)
        self.redo=QPushButton('Tạm dừng')
        self.redo.clicked.connect(self.retry)
        self.redo.setEnabled(False)
        self.out=QPushButton('Thư mục kết quả')
        self.out.clicked.connect(self.open_folder)
        for b in (self.go,self.redo,self.out):
            b.setFocusPolicy(Qt.NoFocus)
            line.addWidget(b)
        self.hint.setText('Tiếng cao bắt đầu thao tác. Tiếng trầm kết thúc, mở mắt nhìn thẳng. '
                          'Nhấn Space để bắt đầu. Máy tự chuyển lượt khi nhận đủ thao tác.')
        if head:
            self.hint.setText('Đặt camera chính diện. Nhìn thẳng khi đếm ngược để lấy tư thế chuẩn. Tiếng cao bắt đầu, tiếng trầm trở về nhìn thẳng.')
        self.progress()
        self.title.setText('Hướng đầu  •  Sau cải tiến' if head else 'Phiên 2   •   Tự kiểm tra thao tác')
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(25)
        if combined:
            self.setWindowTitle('Quay đầu qua lại • 30 lượt' if turns else 'Ngáp và quay đầu qua lại • 60 lượt')
            self.title.setText('Quay đầu qua lại • 15 lượt thử + 15 đối chứng' if turns else 'Ngáp mô phỏng và quay đầu qua lại')
            self.hint.setText('Ngồi tại bàn, nhìn thẳng, bật âm lượng. Nhấn Space khi sẵn sàng. Chỉ quay trong tầm thoải mái.')

    def progress(self):
        n=len(self.rows)
        self.info.setText(f'WINDOWS     /     Đã xác nhận {n} trên 60 lượt     •     Ngưỡng {self.cfg["confirm_seconds"][self.kind]} giây')
        self.bar.setValue(n)
        if self.combined and n<self.total:
            self.k=self.mode.PLAN[n]
            self.kind='Yawning' if self.k<3 else 'RepeatedHeadTurns'
            self.info.setText(f'Đã ghi {n}/{self.total}    •    Lượt {n+1}    /    '+self.mode.NAMES[self.kind])
        if n<self.total:
            self.task,self.duration,_=self.mode.TASKS[self.mode.PLAN[n]]
            if not self.head and self.mode.PLAN[n]==4:
                self.task='Cúi nhẹ đầu, giữ mắt mở'

    def open_folder(self):
        self.base.mkdir(parents=True,exist_ok=True)
        os.startfile(self.folder if self.folder.exists() else self.base)

    def keyPressEvent(self,event):
        if event.key()==Qt.Key_Space and not event.isAutoRepeat() and self.go.isEnabled():
            self.advance()
        else:
            super().keyPressEvent(event)

    def advance(self):
        if self.phase=='idle':
            self.base.mkdir(parents=True,exist_ok=True)
            for path in sorted(self.base.glob('*/phien.json'),reverse=True):
                data=json.loads(path.read_text(encoding='utf-8'))
                if len(data['rows'])<self.total and data['settings']==self.cfg and QMessageBox.question(
                        self,'Tiếp tục phiên trước',f"Đã xác nhận {len(data['rows'])}/{self.total} lượt. Tiếp tục phiên {path.parent.name}?")==QMessageBox.Yes:
                    self.folder=path.parent
                    self.rows=data['rows']
                    self.repeats=data['repeats']
                    self.progress()
                break
            self.phase='ready'
            self.camera=Camera(self.cfg)
            self.camera.frame.connect(self.observe)
            self.camera.error.connect(self.fail)
            self.camera.start()
            self.go.setText('Bắt đầu  •  Space')
            self.go.setEnabled(False)
            self.title.setText(self.task)
            self.status.setText('Đang mở webcam…')
        elif self.phase=='ready':
            if self.head and not self.rows:
                self.tracker=AttentionTracker(self.cfg)
            self.prepare()
        elif self.phase=='saving':
            args=(self.reference,self.trace) if self.head else ()
            rows=self.rows+[self.mode.score(len(self.rows),self.samples,self.stop-self.start,*args)]
            try:
                self.mode.save(self.folder,rows,self.cfg,self.repeats)
            except OSError as e:
                self.go.setText('Thử lưu lại')
                self.go.setEnabled(True)
                QMessageBox.warning(self,'Chưa lưu được','Đóng tệp Excel hoặc CSV đang mở rồi thử lại.\n'+str(e))
                return
            self.rows=rows
            self.progress()
            if len(self.rows)==self.total:
                self.phase='done'
                self.camera.requestInterruption()
                self.title.setText(f'Hoàn thành {self.total} lượt')
                self.preview.setText('Báo cáo và hai bảng CSV đã được lưu.')
                self.go.setEnabled(True)
                self.go.setText('Mở báo cáo')
                self.redo.setEnabled(False)
                self.hint.setText(str(self.folder))
                self.status.clear()
                self.open_report()
            else:
                self.prepare()
        elif self.phase=='done':
            self.open_report()

    def open_report(self):
        try:
            if self.combined:
                os.startfile(self.folder/'BaoCao.xlsx')
            else:
                os.startfile(self.folder/'BaoCao.html')
        except (OSError,ValueError) as e:
            QMessageBox.warning(self,'Chưa mở được báo cáo',str(e))

    def prepare(self):
        self.phase='prep'
        self.go.setEnabled(False)
        self.redo.setEnabled(True)
        self.redo.setText('Tạm dừng')
        self.hint.setText('Mở mắt nhìn thẳng khi đếm ngược. Thực hiện khi nghe tiếng cao. '
                          'Khi nghe tiếng trầm, trở về tư thế ban đầu.')
        self.baseline.clear()
        if self.head:
            self.hint.setText('Đếm ngược nhìn thẳng. Tiếng cao quay theo bên của bạn hoặc cúi đầu theo yêu cầu. Giữ đến tiếng trầm rồi nhìn thẳng. Chỉ quay trong tầm thoải mái.')
        if self.combined:
            self.tracker=AttentionTracker(self.cfg)
            self.cue=0
            self.hint.setText('Đếm ngược nhìn thẳng, khép miệng. Bíp cao bắt đầu, trầm kết thúc. '+
                ('Mỗi bíp cao quay một bên, giữ đến bíp tiếp theo.' if self.k==3 else 'Làm theo dòng chữ trên webcam.'))
        self.until=monotonic()+3

    def retry(self):
        if self.phase=='active':
            tone(False)
        self.repeats+=1
        self.phase='ready'
        self.title.setText(self.task)
        self.go.setText('Bắt đầu lại  •  Space')
        self.go.setEnabled(False)
        self.redo.setEnabled(False)
        self.ready=None

    def fail(self,message):
        self.phase='error'
        self.title.setText('Phiên đã dừng')
        self.preview.setText(message)
        self.go.setEnabled(False)
        self.redo.setEnabled(False)
        self.hint.setText('Các lượt đã xác nhận được giữ lại. Đóng cửa sổ rồi mở lại công cụ.')

    def observe(self,t,image,face,dark):
        if self.phase in ('done','error'):
            return
        self.last=t
        self.preview.setPixmap(QPixmap.fromImage(image).scaled(self.preview.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        self.status.setText('Thiếu sáng' if dark else ('Đã thấy khuôn mặt' if face else 'Chưa thấy khuôn mặt'))
        signals=self.tracker.update(face,None,t)
        if face is None:
            self.ready=None
        elif self.ready is None:
            self.ready=t
        if self.phase=='prep' and face is not None:
            self.baseline.append((t,self.reading(face)))
        if self.phase in ('active','tail') and t>=self.start:
            if self.phase=='tail' and t>self.stop+TAIL:
                return
            value=self.reading(face)
            if self.turns and value:
                value=(*value,len(self.tracker.turns))
            self.trace.append((t-self.start,value))
            if dark:
                self.proc.reset()
            mouth=self.combined and face is not None and face.mar>=self.cfg['mar']*.5
            alerts=list(self.proc.update(signals,t,mouth_open=mouth))
            self.samples.append((t-self.start,face is not None,dark,any(e.kind==self.kind for e in alerts)))

    def tick(self):
        now=monotonic()
        ok=self.ready is not None and now-self.ready>=1 and now-self.last<.4
        if self.phase=='ready':
            self.go.setEnabled(ok)
        elif self.phase=='prep':
            if not ok:
                self.until=now+3
                self.title.setText('Mở mắt, nhìn thẳng vào webcam')
            elif self.head and self.tracker.pose.baseline is None:
                self.title.setText('Đang lấy mốc • Nhìn thẳng vào webcam')
                self.until=max(self.until, now+1)
            elif now>=self.until:
                self.reference=[x for t,x in self.baseline if x and now-t<1.6]
                self.trace=[]
                self.samples=[]
                self.proc.reset()
                self.start=now
                self.phase='active'
                tone(True)
                self.title.setText(self.task+'   •   Bắt đầu')
                if self.combined:
                    self.title.setText({2:'Mở miệng',3:'Quay trái',4:'Quay một bên'}.get(self.k,self.task))
            else:
                self.title.setText(f'{self.feedback}{self.task}   •   {int(self.until-now)+1} s')
        elif self.phase in ('active','tail'):
            if now-self.last>.65:
                self.retry()
                self.hint.setText('Luồng camera bị gián đoạn. Vui lòng thực hiện lại lượt này.')
            elif self.phase=='active' and now>=self.start+self.duration:
                self.stop=now
                tone(False)
                self.phase='tail'
                self.title.setText('Trở về nhìn thẳng' if self.head else 'Mở mắt, nhìn thẳng')
            elif self.phase=='active' and self.combined:
                cues={2:[(1,'Khép miệng')],3:[(2,'Quay phải'),(4,'Quay trái')],4:[(2,'Nhìn thẳng')]}.get(self.k,[])
                if self.cue<len(cues) and now-self.start>=cues[self.cue][0]:
                    self.title.setText(cues[self.cue][1])
                    self.cue+=1
                    tone(True)
            elif self.phase=='tail' and now>=self.stop+TAIL:
                issue=self.check(self.mode.PLAN[len(self.rows)],self.duration,self.reference,self.trace)
                if issue:
                    self.retry()
                    self.feedback=''
                    self.title.setText('Cần thử lại   •   '+self.task)
                    self.hint.setText(issue+' Nhấn Space để làm lại lượt này.')
                else:
                    self.feedback='Đã ghi ✓   '
                    self.phase='saving'
                    self.redo.setEnabled(False)
                    self.advance()

    def closeEvent(self,event):
        self.timer.stop()
        if self.camera:
            self.camera.requestInterruption()
            if not self.camera.wait(2000):
                self.fail('Đang đóng camera. Vui lòng đóng lại sau vài giây.')
                event.ignore()
                return
        event.accept()


if __name__=='__main__':
    app=QApplication(sys.argv)
    window=Window(head='--head' in sys.argv,combined='--combined' in sys.argv,turns='--turns' in sys.argv)
    window.show()
    if window.combined:
        QTimer.singleShot(0,window.advance)
    sys.exit(app.exec())
