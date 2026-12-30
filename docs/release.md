**DocCheck v1.0.0** · [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0) · SPDX `Apache-2.0` · © 2026 emirzhan

[LICENSE](https://github.com/emirzhan/DocCheck/blob/v1.0.0/LICENSE) · [NOTICE](https://github.com/emirzhan/DocCheck/blob/v1.0.0/NOTICE) · [Third-party licenses and library replacement](https://github.com/emirzhan/DocCheck/blob/v1.0.0/THIRD_PARTY_NOTICES.md) · [Аудит компонентов](https://github.com/emirzhan/DocCheck/blob/v1.0.0/docs/dependency-audit.md)

**Library sources · Исходники библиотек · Кітапханалардың бастапқы коды**

- [Qt 6.12.1](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/qt-everywhere-src-6.12.1.tar.xz) · [PySide6 and Shiboken6 6.12.1](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz)
- Windows OCR — `libiconv-1.18-source.zip`
- Linux AppImage — `AppImage-runtime-source.zip`

## English

The license has changed to Apache-2.0. The official app remains free. This release improves handling of damaged ZIP entries, long Unicode text, cancelled scans, backups and reminder templates. It checks the installed files against the build, uses the system Microsoft runtime and excludes GNU Readline and Pillow ImageMath from the packages. See the [build dependency advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) for source installations.

DocCheck compares a month’s client files with your checklist. The matrix shows missing documents, duplicates and mismatched dates. Review the evidence, export the results and prepare a separate reminder for each client. Try **Explore demo** to see a fictional project with six companies.

The original code is open source under Apache-2.0. You can use, modify and redistribute it, including commercially, under the license terms. Third-party components keep their own licenses. View notices offline under **Settings → About**. Each platform has a CycloneDX inventory (`.cdx.json`) and a license archive (`-notices.zip`) under **Assets**.

**Before installing or upgrading**, check the download against `SHA256SUMS.txt`. Back up the projects and original documents separately and close DocCheck.

- **Windows 10/11 x64** — install or update the [Microsoft Visual C++ v14 x64 runtime](https://aka.ms/vc14/vc_redist.x64.exe) separately. Run the EXE installer under the same user account. For portable use, extract the ZIP to a new folder, copy only the old `data` folder beside `portable.flag` and run `DocCheck.exe`. OCR is built in.
- **Linux x86-64** — save the AppImage, run `chmod u+x DocCheck-Linux.AppImage`, then `./DocCheck-Linux.AppImage`. Compatible desktop libraries are required.
- **macOS Apple Silicon** — open the DMG and copy DocCheck to Applications. Replace the existing app when updating.

Local checks work offline. For OCR on Linux and macOS, install Tesseract with the required language packs. This build has no trusted publisher signature or Apple notarization. Verify uncertain matches and OCR results against the originals.

## Русский

Проект перешёл на Apache-2.0. Официальная программа остаётся бесплатной. Исправлена обработка повреждённых записей ZIP, длинных текстов Unicode, отмены сканирования, резервных копий и шаблонов напоминаний. Сборка сверяет установленные файлы с оригиналами и использует системные библиотеки Microsoft. В пакетах исключены GNU Readline и Pillow ImageMath. При установке из исходников учитывайте [предупреждение о зависимости](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9).

DocCheck сверяет файлы клиентов с перечнем за месяц. Матрица показывает пропуски, дубликаты и документы за другой период. Проверьте основания решения, выгрузите отчёт и подготовьте отдельное напоминание для каждого клиента. Кнопка **Открыть пример** создаёт проект с шестью вымышленными компаниями.

Собственный код DocCheck открыт под лицензией Apache-2.0. На её условиях разрешены использование, доработка и распространение, в том числе в коммерческих целях. У сторонних компонентов свои лицензии. Уведомления доступны без интернета в разделе **Настройки → О программе**. В **Assets** для каждой платформы есть перечень компонентов CycloneDX (`.cdx.json`) и архив лицензий (`-notices.zip`).

**Перед установкой или обновлением** сверьте хеш файла с `SHA256SUMS.txt`. Сохраните резервную копию проектов, отдельно скопируйте оригиналы документов и закройте DocCheck.

- **Windows 10/11 x64** — отдельно установите или обновите [Microsoft Visual C++ v14 x64](https://aka.ms/vc14/vc_redist.x64.exe). Запустите установщик EXE от имени того же пользователя. Переносимую версию распакуйте из ZIP в новую папку, при обновлении перенесите только прежнюю папку `data` рядом с `portable.flag` и запустите `DocCheck.exe`. Распознавание текста встроено.
- **Linux x86-64** — сохраните AppImage, выполните `chmod u+x DocCheck-Linux.AppImage`, затем `./DocCheck-Linux.AppImage`. Нужны совместимые библиотеки графического окружения.
- **macOS на Apple Silicon** — откройте DMG и перенесите DocCheck в папку «Программы». При обновлении замените прежнее приложение.

Проверка локальных файлов работает без интернета. Для OCR в Linux и macOS установите Tesseract с нужными языковыми пакетами. У сборки нет подписи доверенного издателя и нотариального заверения Apple. Сверяйте спорные совпадения и распознанный текст с оригиналами.

## Қазақша

Жоба Apache-2.0 лицензиясына көшті. Ресми бағдарлама тегін. Зақымдалған ZIP жазбаларын, ұзын Unicode мәтіндерін, сканерлеуді тоқтатуды, сақтық көшірмелерді және еске салу үлгілерін өңдеу түзетілді. Орнатылған файлдар құрастыру нәтижесімен салыстырылады. Бағдарлама Microsoft жүйелік кітапханаларын пайдаланады. GNU Readline және Pillow ImageMath пакеттерге кірмейді. Бастапқы кодтан орнатқанда [тәуелділік туралы ескертуді](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) ескеріңіз.

DocCheck клиенттердің файлдарын есепті айдың тізімімен салыстырады. Матрицада жетіспейтін, қайталанған және басқа кезеңге тиесілі құжаттар көрінеді. Шешімнің негізін тексеріп, есепті экспорттаңыз және әр клиентке жеке еске салу хатын дайындаңыз. **Мысалды ашу** түймесі арқылы алты ойдан шығарылған компаниясы бар жобаны қарап шығыңыз.

DocCheck жобасының өз коды Apache-2.0 лицензиясы бойынша ашық. Лицензия шарттарына сай бағдарламаны пайдалануға, өзгертуге және таратуға, соның ішінде коммерциялық мақсатта қолдануға болады. Үшінші тарап компоненттерінің өз лицензиялары бар. Хабарламаларды **Баптаулар → Бағдарлама туралы** бөлімінен интернетсіз оқуға болады. **Assets** бөлімінде әр платформа үшін CycloneDX пішіміндегі компоненттер тізімі (`.cdx.json`) және лицензиялар мұрағаты (`-notices.zip`) бар.

**Орнату немесе жаңарту алдында** файлдың бақылау сомасын `SHA256SUMS.txt` файлындағы мәнмен салыстырыңыз. Жобалар мен түпнұсқа құжаттардың сақтық көшірмелерін бөлек жасап, DocCheck қолданбасын жабыңыз.

- **Windows 10/11 x64** — [Microsoft Visual C++ v14 x64](https://aka.ms/vc14/vc_redist.x64.exe) пакетін бөлек орнатыңыз немесе жаңартыңыз. EXE орнатқышын сол пайдаланушы тіркелгісінен іске қосыңыз. Тасымалды нұсқаның ZIP мұрағатын жаңа қалтаға шығарыңыз. Жаңарту кезінде ескі нұсқадан тек `data` қалтасын `portable.flag` файлының жанына көшіріп, `DocCheck.exe` файлын іске қосыңыз. Мәтінді тану құралы бағдарламаға кіріктірілген.
- **Linux x86-64** — AppImage файлын сақтап, `chmod u+x DocCheck-Linux.AppImage`, содан кейін `./DocCheck-Linux.AppImage` пәрменін орындаңыз. Графикалық ортаның үйлесімді кітапханалары қажет.
- **Apple Silicon процессоры бар macOS** — DMG бейнесін ашып, DocCheck қолданбасын Applications қалтасына көшіріңіз. Жаңарту кезінде бұрынғы қолданбаны ауыстырыңыз.

Жергілікті файлдарды интернетсіз тексеруге болады. Linux пен macOS жүйелерінде мәтінді тану үшін Tesseract пен қажетті тілдік пакеттерді орнатыңыз. Бұл нұсқада сенімді баспагердің цифрлық қолтаңбасы жоқ әрі ол Apple нотариаттық тексеруінен өтпеген. Күмәнді сәйкестіктер мен танылған мәтінді түпнұсқамен салыстырыңыз.
