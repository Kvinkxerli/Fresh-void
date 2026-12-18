# Fresh Void

**Fresh Void — fresh sound from the Void**  
Музыкальный плеер с тёмным интерфейсом на **Python**, **PySide6** и **PostgreSQL**.

Репозиторий: https://github.com/Kvinkxerli/Fresh-void  
Авторы: **Kvinkxerli** и **Kniewew**

---

## Что реализовано

- **Авторизация и роли** (`login_screen.py`): вход, регистрация, сохранение сессии в `settings.json` и роли пользователей (`user`, `artist`, `admin`).
- **Аудиоплеер** (`player.py`): воспроизведение на базе `QMediaPlayer` и `QAudioOutput`, перемотка, регулировка громкости, `Shuffle` и `Repeat`, автопереход в конце трека.
- **Библиотека треков** (`home_window_upd1.py`): загрузка списка треков из PostgreSQL, хранение аудио в `music/` и обложек в `covers/` (при отсутствии обложки — генерация градиентной обложки с инициалами).
- **Поиск**: мгновенная фильтрация треков на главной странице.
- **Плейлисты и реакции**: раздел «Избранное», пользовательские плейлисты (`playlists`, `playlist_tracks`), лайки (`likes`) и дизлайки (`dislikes` скрывают трек с главной).
- **Экран «Сейчас играет»**: полноэкранный оверлей с плавным появлением, крупной обложкой, жанром и выдвижной панелью текста песни (`lyrics`).
- **Админ-панель**: доступна пользователям со статусом `admin` для добавления новых треков (аудио, обложка, жанр, текст) прямо из интерфейса.
- **Системный трей**: при закрытии окна приложение сворачивается в трей (`QSystemTrayIcon`), полный выход — через меню в трее.
- **Горячие клавиши**: `Space` — пауза/воспроизведение, `F11` — полный экран, `Ctrl+F` — поиск, `Esc` — свернуть «Сейчас играет».

---

## Стек

- Python 3.x
- PySide6 (`QtWidgets`, `QtMultimedia`, `QtGui`, `QtCore`)
- PostgreSQL (`psycopg2`)

---

## Структура проекта

- `main.py` — точка входа (запускает окно входа, затем главное окно)
- `login_screen.py` — окно входа и регистрации
- `home_window_upd1.py` — главное окно, плеер, плейлисты, оверлей, админ-панель, трей
- `player.py` — обёртка `AudioPlayer` поверх `QMediaPlayer`
- `theme.py` — тёмная палитра интерфейса
- `res_rc.py` / `res-rc.qrc` — скомпилированные иконки и ресурсы
- `fresh-void.dump` — дамп базы данных PostgreSQL (`fresh_void`)
- `settings.json` — локальные настройки (размер окна, громкость, режимы плеера, данные сессии)
- `music/`, `covers/` — локальные папки с аудиофайлами и обложками

---

## Запуск

1. Установите зависимости:
   ```bash
   pip install PySide6 psycopg2
   ```

2. Разверните базу данных PostgreSQL (`fresh_void`, порт `5432`) из `fresh-void.dump`:
   ```bash
   createdb -U postgres -E UTF8 fresh_void
   pg_restore -U postgres -d fresh_void --no-owner fresh-void.dump
   ```

3. Запустите приложение:
   ```bash
   python main.py
   ```
ИЛИ cd "D:\Fresh Void"
.\.venv\Scripts\pyinstaller.exe --clean --noconfirm --onefile --windowed --icon="icons/fresh_void.ico" --name="FreshVoid" --add-data "icons;icons" main.py
