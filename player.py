import os
import sys
from PySide6.QtCore import QObject, QUrl, Signal, Qt
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QPushButton,
    QApplication,
    QSlider,
    QGridLayout,
    QComboBox,
)

class AudioPlayer(QObject):
    '''Класс аудиоплеера'''
    position_changed = Signal(int) #Включаем Сигналы
    duration_changed = Signal(int)
    state_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_output)

        # Громкость по умолчанию 100% (диапазон QAudioOutput: 0.0..1.0)
        self.audio_output.setVolume(1.0)

        # Пробрасываем сигналы Qt наружу
        self.player.positionChanged.connect(self.position_changed.emit)
        self.player.durationChanged.connect(self.duration_changed.emit)
        self.player.playbackStateChanged.connect(self._on_state_changed)

    def _on_state_changed(self, state):
        is_playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.state_changed.emit(is_playing)

    def load_file(self, filepath: str, auto_play: bool = True): # Загрузка файлов из директории filepath
        abs_path = os.path.abspath(filepath)
        self.player.setSource(QUrl.fromLocalFile(abs_path))
        if auto_play:
            self.player.play()

    def toggle_play_pause(self): # Плей и пауза музыки
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def set_position_ms(self, pos_ms: int): # Изменение позиции трека
        self.player.setPosition(pos_ms)

    def get_position_ms(self) -> int: # Получение позиции трека
        return self.player.position()

    def set_volume(self, value_0_100: int): # Микшер громкости: принимает 0..100 от QSlider, переводит в 0.0..1.0.
        clamped = max(0, min(100, value_0_100))
        self.audio_output.setVolume(clamped / 100.0)

    def set_muted(self, muted: bool):
        self.audio_output.setMuted(muted)

    def is_muted(self) -> bool:
        return self.audio_output.isMuted()


class PlayerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._is_seeking = False
        self._was_playing = False

        self.setWindowTitle("Fresh Void")
        self.setGeometry(300, 300, 600, 600)
        self.grid = QGridLayout()
        self.box = QWidget()
        self.box.setLayout(self.grid)
        self.setCentralWidget(self.box)

        self.player = AudioPlayer(self) # Инициализация плеера

        self.playlist = QComboBox(self) # Комбобокс для выбора трека
        self.grid.addWidget(self.playlist, 0, 0, 1, 3)

        music_dir = "music" # Директория
        if os.path.isdir(music_dir):
            for i in sorted(os.listdir(music_dir)):
                print(i)
                self.playlist.addItem(i)

        if self.playlist.count() > 0: # Если есть файлы то вставляет в комбобокс и загружает в плеер
            filepath = os.path.join(music_dir, self.playlist.currentText())
            self.player.load_file(filepath, auto_play=False)

        self.playlist.currentTextChanged.connect(self._on_track_selected) # Коннект к функции при изменении трека

        self.btn = QPushButton("Включить музяку", self)
        self.btn.clicked.connect(self.player.toggle_play_pause)
        self.player.state_changed.connect(self._on_play_state_changed)
        self.grid.addWidget(self.btn, 1, 0, 1, 1)

        self.btn_mute = QPushButton("Мут музяки", self)
        self.btn_mute.setCheckable(True)
        self.btn_mute.clicked.connect(self.player.set_muted)
        self.grid.addWidget(self.btn_mute, 1, 2, 1, 1)

        self.slider_volume = QSlider(Qt.Orientation.Horizontal, self) # Слайдер громкости
        self.slider_volume.setRange(0, 100)
        self.slider_volume.setValue(100)
        self.slider_volume.valueChanged.connect(self.player.set_volume)
        self.grid.addWidget(self.slider_volume, 2, 0, 1, 1)

        self.slider_timeline = QSlider(Qt.Orientation.Horizontal, self)
        self.slider_timeline.setRange(0, 0)
        self.player.duration_changed.connect(self.slider_timeline.setMaximum)
        self.player.position_changed.connect(self._on_position_changed)
        self.slider_timeline.sliderPressed.connect(self._on_seek_pressed)
        self.slider_timeline.sliderReleased.connect(self._on_seek_released)
        self.grid.addWidget(self.slider_timeline, 2, 2, 1, 1)

    def _on_play_state_changed(self, is_playing: bool):
        self.btn.setText("Пауза" if is_playing else "Включить музяку")

    def _on_seek_pressed(self):
        self._is_seeking = True
        self._was_playing = (
            self.player.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        )

    def _on_seek_released(self):
        self.player.set_position_ms(self.slider_timeline.value())
        if not self._was_playing:
            self.player.toggle_play_pause()
        self._is_seeking = False

    def _on_position_changed(self, pos_ms: int):
        if not self._is_seeking:
            self.slider_timeline.setValue(pos_ms)

    def _on_track_selected(self, filename: str):
        if filename:
            self.slider_timeline.setValue(0)
            self.player.load_file(os.path.join("music", filename), auto_play=True)

if __name__ == "__main__":
    from theme import apply_dark_theme
    app = QApplication(sys.argv)
    apply_dark_theme(app)
    window = PlayerWindow()
    window.show()
    sys.exit(app.exec())