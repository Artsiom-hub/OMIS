#!/usr/bin/env python3
"""Точечный патч «Маршрут» v3 → v4, сохраняющий внешний вид и данные.

Использование:
  python fix_marshrut_v4.py --project C:/path/to/Marshrut_Python
  python fix_marshrut_v4.py --archive Marshrut_Python_v3_Fixed.zip
Без аргументов ищет предыдущую сборку рядом с собой или в текущей папке.
"""
from __future__ import annotations
import argparse
import ast
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

class PatchError(Exception): pass

def modify_or_already(s: str, old: str, new: str, name: str) -> str:
    if old in s:
        return s.replace(old, new)
    if new in s:
        return s
    raise PatchError(f'Не удалось найти {name}. Нужна сборка «Маршрут» v3.')

def patch_js(s: str) -> str:
    # Кнопки, создаваемые btn(), находятся внутри <form>, где button по умолчанию submit.
    # Исправление для «Отмена» на экранах создания посылки, сотрудника, пункта.
    s = modify_or_already(s, 'return `<button class="btn btn-${kind}"',
                              'return `<button type="button" class="btn btn-${kind}"',
                              'кнопки навигации')
    # Внутреннее окно гасит bubbling всех click, поэтому document не получает
    # data-action="close-modal". Привязываем прямой обработчик лишь к отмене.
    modal_prefix="function modal(html){$('#overlay').innerHTML=`"
    if "querySelectorAll('button[data-action=\"close-modal\"]')" not in s:
        pos=s.find(modal_prefix)
        if pos<0:raise PatchError('Не найдена функция modal()')
        end=s.find('`;}',pos)
        if end<0:raise PatchError('Не найден конец modal()')
        end+=3
        addition='''$('#overlay').querySelectorAll('button[data-action="close-modal"]').forEach(button => {
          button.addEventListener('click', event => {
            event.preventDefault();
            event.stopPropagation();
            closeModal();
          });
        });'''
        s=s[:end-1]+addition+s[end-1:]
    # Макет «Роли и разрешения»: три информативных столбца, без изменения ролей.
    edit_cell='''<td>${can('roles.manage')?`<button class="btn btn-small btn-light" data-roleedit="${role.id}">Изменить</button>`:''}</td>'''
    if edit_cell in s:
        s=s.replace(edit_cell,'')
    elif 'data-roleedit="${role.id}"' in s:
        raise PatchError('Непредусмотренный формат кнопки редактирования роли')
    s=s.replace('if(element.dataset.roleedit){roleModal(Number(element.dataset.roleedit));return;}','')
    s=s.replace('Версия 3.0','Версия 4.0')
    return s

def patch_db(s: str) -> str:
    # Оператор сохраняет parcels.move и parcels.assign; убираем ТОЛЬКО
    # курьерские права, чтобы не было доступа к отдельному разделу доставок.
    m=re.search(r"('Оператор'\s*:\s*)\[([^\]]*)\]",s)
    if not m:raise PatchError('Не найдены разрешения Оператора')
    try:permissions=ast.literal_eval('['+m.group(2)+']')
    except Exception as e:raise PatchError(f'Невозможно прочитать разрешения: {e}')
    updated=[x for x in permissions if x not in ('deliveries.read','deliveries.complete')]
    for required in ('parcels.read','parcels.create','parcels.move','parcels.assign'):
        if required not in updated:updated.append(required)
    if updated != permissions:
        s=s[:m.start()]+m.group(1)+repr(updated)+s[m.end():]
    # Существующая база версии 3 сохраняет посылки и события, удаляются лишь
    # два назначения permissions в таблице role_permissions.
    if 'def migrate_operator_permissions_v4(self):' not in s:
        marker='    def seed(self):'
        if marker not in s:raise PatchError('В database.py не найдена функция seed()')
        migration='''    def migrate_operator_permissions_v4(self):
        """v4: убрать оператору доступ в доставки; не изменять посылки."""
        version = self.connection.execute('PRAGMA user_version').fetchone()[0]
        if version < 4:
            operator = self.one('SELECT id FROM roles WHERE name=?', ('Оператор',))
            if operator:
                self.execute("""DELETE FROM role_permissions
                    WHERE role_id=? AND permission_id IN (
                        SELECT id FROM permissions
                        WHERE code IN ('deliveries.read', 'deliveries.complete'))""",
                    (operator['id'],))
                for code in ('parcels.move', 'parcels.assign'):
                    permission = self.one('SELECT id FROM permissions WHERE code=?', (code,))
                    if permission:
                        self.execute('INSERT OR IGNORE INTO role_permissions(role_id,permission_id) VALUES(?,?)',
                                     (operator['id'], permission['id']))
            self.connection.execute('PRAGMA user_version=4')

'''
        s=s.replace(marker,migration+marker,1)
        if '        self.migrate()' in s:
            s=s.replace('        self.migrate()', '        self.migrate()\n        self.migrate_operator_permissions_v4()',1)
        else:
            seed_call="        if not self.one('SELECT id FROM roles LIMIT 1'):\n            self.seed()"
            if seed_call not in s:raise PatchError('Не найдена инициализация базы')
            s=s.replace(seed_call,seed_call+'\n        self.migrate_operator_permissions_v4()',1)
    return s

def patch_html(s: str) -> str:
    return re.sub(r'\?v=3(?=["\'])','?v=4',s)

def patch_server(s: str) -> str:
    # Новый порт, чтобы не попадать на предыдущую запущенную сборку.
    return (s.replace('Marshrut/3.0','Marshrut/4.0')
             .replace('Маршрут 3.0','Маршрут 4.0')
             .replace('default=8788','default=8790')
             .replace('8789','8791'))

def patch_runner(s: str) -> str:
    return s.replace('8788','8790')

def patch_readme(s: str) -> str:
    note='''## Исправления версии 4.0

- «Отмена» во всех формах возвращает к списку без сохранения данных.
- «Отмена» в модальных окнах изменения статуса и назначения курьера закрывает окно.
- Кнопка «Изменить» в таблице «Роли и разрешения» убрана (как на макете).
- Оператор может по-прежнему менять статус в **карточке посылки** и назначать курьера,
  но раздел «Курьерские доставки» ему недоступен. Сам раздел работает для курьера и администратора.
- В существующей SQLite-базе обновляются только разрешения оператора;
  отправления, сотрудники и история событий не удаляются.
- Новая сборка работает по адресу http://127.0.0.1:8790 (прежний порт — 8788).

'''
    if '## Исправления версии 4.0' in s:return s
    return note+s

def locate_project(folder: Path) -> Path | None:
    for p in (folder,folder/'Marshrut_Python'):
        if (p/'app.py').is_file() and (p/'static'/'app.js').is_file() and (p/'core'/'database.py').is_file():return p
    return None

def apply_patch(project: Path,backup=True):
    project=Path(project).resolve()
    changes={}
    for relative,fn in [('static/app.js',patch_js),('core/database.py',patch_db),
                        ('static/index.html',patch_html),('app.py',patch_server),
                        ('RUN_WINDOWS.bat',patch_runner),('README.md',patch_readme)]:
        path=project/relative
        if not path.is_file():raise PatchError('Файл не найден: '+str(path))
        original=path.read_text(encoding='utf-8-sig')
        edited=fn(original)
        if path.suffix=='.py':compile(edited,str(path),'exec')
        changes[path]=(original,edited)
    if backup:
        for path,(original,edited) in changes.items():
            if edited!=original:
                output=project/'.backup_before_v4'/path.relative_to(project)
                output.parent.mkdir(parents=True,exist_ok=True)
                if not output.exists():output.write_text(original,encoding='utf-8')
    for path,(original,edited) in changes.items():
        if edited!=original:path.write_text(edited,encoding='utf-8')
    print('Исправлено:',project)
    print('1. Кнопки «Отмена» в формах и диалогах')
    print('2. Удалена кнопка «Изменить» в ролях')
    print('3. Оператор без курьерского раздела, но с изменением статуса в посылке')
    print('4. Права старой базы обновятся при следующем запуске')
    print('Теперь запустите RUN_WINDOWS.bat; адрес: http://127.0.0.1:8790')

def patch_archive(archive:Path) -> Path:
    archive=Path(archive).resolve()
    if not archive.is_file():raise PatchError('Архив не найден: '+str(archive))
    output=archive.with_name('Marshrut_Python_v4_Fixed.zip')
    with tempfile.TemporaryDirectory() as tmp:
        directory=Path(tmp)
        with zipfile.ZipFile(archive) as z:
            for member in z.infolist():
                path=Path(member.filename)
                if path.is_absolute() or '..' in path.parts:raise PatchError('Небезопасный путь в архиве')
            z.extractall(directory)
        project=locate_project(directory)
        if not project:raise PatchError('В архиве не найден исходный проект с app.py')
        apply_patch(project,backup=False)
        with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=8) as out:
            for f in sorted(directory.rglob('*')):
                if f.is_file():out.write(f,f.relative_to(directory))
        with zipfile.ZipFile(output) as z:
            if z.testzip() is not None:raise PatchError('Ошибка итогового архива')
    print('Создан полный обновлённый ZIP:',output)
    return output

def find_source() -> tuple[str,Path]:
    folders=list(dict.fromkeys([Path.cwd(),Path(__file__).resolve().parent,Path.cwd().parent]))
    for folder in folders:
        project=locate_project(folder)
        if project:return 'project',project
    for folder in folders:
        for z in sorted(folder.glob('*.zip')):
            if z.name.lower().startswith('marshrut_python') and not z.name.endswith('_v4_Fixed.zip'):
                return 'archive',z
    raise PatchError('Нужна распакованная папка Marshrut_Python или архив Marshrut_Python_v3_Fixed.zip')

def main():
    parser=argparse.ArgumentParser(description='Исправить отмену, роли и доступ оператора в «Маршрут»')
    opts=parser.add_mutually_exclusive_group()
    opts.add_argument('--project',type=Path)
    opts.add_argument('--archive',type=Path)
    args=parser.parse_args()
    try:
        if args.project:apply_patch(locate_project(args.project) or args.project)
        elif args.archive:patch_archive(args.archive)
        else:
            kind,path=find_source()
            if kind=='project':apply_patch(path)
            else:patch_archive(path)
    except (PatchError,OSError,zipfile.BadZipFile,SyntaxError) as e:
        print('ОШИБКА:',e,file=sys.stderr)
        sys.exit(1)

if __name__=='__main__':main()
