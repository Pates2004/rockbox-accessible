# RG35XX H z Knulli — instalacja, mowa i sterowanie Rockboxem

[English](RG35XXH-KNULLI.md)

Instrukcja dla **Anbernic RG35XX H**, sprawdzona z dokumentacją i źródłami
2026-12-13. Dotyczy naszego **Mespeak r49 controls alpha 2 z 2026-12-11**.
Próby na fizycznej konsoli pozostają do wykonania. Nazwy menu Knulli mogą
różnić się między wydaniami; poniżej podano także nazwy angielskie.

## 1. Dwie niezależne funkcje mowy

| Gdzie jesteś | Co czyta | Jak włączyć |
| --- | --- | --- |
| Menu Knulli, czyli EmulationStation | Systemowy czytnik ekranu, jeśli obraz go zawiera | Start → System Settings → Screen Reader (Text to Speech) |
| W naszej aplikacji Rockbox | Talkbox z wbudowanym Mespeakiem | Trzy krótkie naciśnięcia Select albo przygotowanie konfiguracji z punktu 5 |
| W PortMasterze lub innej aplikacji | Dostępność tej konkretnej aplikacji | Włączenie powyższych czytników nie zapewnia jej automatycznie |

Talkbox jest dostarczony razem z Rockboxem i działa bez Internetu. Nie wymaga
instalowania systemowego eSpeaka, pobierania plików głosowych ani włączenia
czytnika Knulli. Knulli używa własnej biblioteki mowy; nie zastępuj jej plikami
z naszego Rockboxa.

## 2. Przygotowanie Knulli i karty

Jeżeli Knulli już działa, przejdź do punktu 3.

1. Pobierz obraz przeznaczony dokładnie dla **RG35XX H** z
   [oficjalnych wydań Knulli](https://github.com/knulli-cfw/distribution/releases).
2. Rozpakuj obraz i zapisz go narzędziem do obrazów na wybranej karcie microSD.
   Ten zapis usuwa wcześniejszą zawartość karty.
3. Uruchom konsolę z kartą systemową w TF1; przy pierwszym starcie pozostaw TF2 pusty.
   Poczekaj na zakończenie instalacji.
4. Nie formatuj partycji, których Windows nie rozpoznaje. Do plików użytkownika
   służy obszar SHARE, a nie partycja startowa BATOCERA.

Szczegóły: [instalacja Knulli](https://knulli.org/play/install/) oraz
[RG35XX H](https://knulli.org/devices/anbernic/rg35xx-h/).
Drugą kartę można przygotować później według
[instrukcji TF2](https://knulli.org/play/add-games/second-sd-card/).
Po zmianie nośnika danych używaj katalogu `roms/ports` należącego do aktywnego SHARE.

W menu Knulli domyślnie A zatwierdza, B cofa, krzyżak wybiera, a Start otwiera
menu główne. Na obudowie RG: A jest po prawej, B na dole, X u góry, Y po lewej.
Źródło: [podstawowe przyciski Knulli](https://knulli.org/play/basic-inputs/).

## 3. Mowa w samym Knulli

W źródłach menu przełącznik znajduje się w **Start → System Settings →
Screen Reader (Text to Speech)**, czyli ustawieniach systemowych, nie
ustawieniach interfejsu. Włącz go, wyjdź z menu i sprawdź odczyt kilku pozycji.
Polski język systemu wybiera się w **System Settings → Language → Polish**.

**Jeżeli przełącznika nie ma, nie oznacza to błędu Twojej obsługi.** Pojawia się
tylko w kompilacji z TTS i po poprawnym uruchomieniu biblioteki mowy. Obecność
tej funkcji w kodzie Knulli nie dowodzi, że zawiera ją każdy gotowy obraz H700.
Nie potwierdziliśmy jej działania w zainstalowanym obrazie na konsoli. Samo
wgranie Rockboxa nie doda brakującego czytnika do menu systemu.

### Opcjonalnie: zapis ustawienia przed startem menu

W obrazie, który **już obsługuje TTS**, jego zapisane ustawienie to:

```xml
<bool name="TTS" value="true" />
```

Jest to element wewnątrz istniejącego `<config>` w pliku:

```text
/userdata/system/configs/emulationstation/es_settings.cfg
```

Z perspektywy SHARE jest to `system/configs/emulationstation/es_settings.cfg`.
Edytuj go tylko przy zamkniętym EmulationStation, np. na karcie po poprawnym
wyłączeniu konsoli i z użyciem systemu potrafiącego odczytać jej partycję.
Najpierw zachowaj własną kopię pliku. Zmień istniejący wpis TTS albo dodaj jeden
wpis, pozostawiając pozostałą konfigurację i poprawną strukturę XML.
Uruchom Knulli ponownie. Działające menu może przy zamykaniu nadpisać zmiany
wprowadzone równolegle. Ten wpis nie doinstaluje brakującego silnika.

Źródła: [przełącznik w menu](https://github.com/knulli-cfw/batocera-emulationstation/blob/10834d004ec3de0808703b46220b6a8574d53218/es-app/src/guis/GuiMenu.cpp),
[silnik i język polski](https://github.com/knulli-cfw/batocera-emulationstation/blob/10834d004ec3de0808703b46220b6a8574d53218/es-core/src/TextToSpeech.cpp),
[zapis ustawień](https://github.com/knulli-cfw/batocera-emulationstation/blob/10834d004ec3de0808703b46220b6a8574d53218/es-core/src/Settings.cpp),
[ścieżka konfiguracji](https://github.com/knulli-cfw/batocera-emulationstation/blob/10834d004ec3de0808703b46220b6a8574d53218/es-core/src/Paths.cpp).

Jeżeli obraz nie ma działającego czytnika, pierwsze ustawienie sieci i wybranie
portu może wymagać pomocy drugiej osoby. Przygotowanie polskiego Talkboxa przed
startem aplikacji nadal jest możliwe — punkt 5.

## 4. Sieć, PortMaster i dostęp z komputera

1. W Knulli otwórz **Start → Network Settings**. Włącz Wi-Fi, wybierz SSID,
   wpisz hasło i wyjdź z menu. Sprawdź pokazany adres IP.
2. Zainstaluj PortMaster przez **Start → Device Settings → Install Portmaster**.
   Starszy obraz może mieć w kategorii **Ports** pozycję `Install.PortMaster`.
3. Jeżeli kopiujesz pliki przez sieć, włącz **Start → System Settings → Services → SAMBA**.
   W nowszych wydaniach udostępnianie plików nie musi być domyślnie włączone.
4. Na Windows wpisz w pasku adresu Eksploratora `\\KNULLI\share`.
   Jeśli nazwa nie działa, użyj `\\ADRES_IP\share`, zastępując `ADRES_IP`
   adresem konsoli. Jeśli system pyta o logowanie, użyj konta `root` i bieżącego
   hasła konsoli; jest pokazane w System Settings → Security.

Źródła: [sieć](https://knulli.org/configure/networking/),
[PortMaster](https://knulli.org/systems/portmaster/) i
[transfer plików](https://knulli.org/play/add-games/network-transfer/).
Internet jest potrzebny do instalacji/aktualizacji PortMastera; lokalne
odtwarzanie i mowa w Rockboxie go nie potrzebują.

## 5. Wgranie właściwego Rockboxa

Pobierz **`rockbox-mespeak-r49-rg35xxh-alpha7-20261226-portmaster.zip`** z
[naszego wydania](https://github.com/Pates2004/rockbox-accessible/releases/tag/mespeak-r49-rg35xxh-alpha7-20261226).
Pliki `win` są symulatorem dla komputera, a `source.tar.gz` to źródła.

Rozpakuj ZIP do `share\roms\ports`, czyli `/userdata/roms/ports` na konsoli.
Układ ma być następujący:

```text
roms/ports/
  Rockbox Accessible.sh
  rockbox-accessible/
    rockbox
    Accessible-Polish.cfg
    .rockbox/
      config.cfg
      espeak-data/
      langs/
      rocks/
```

Przenieś oba elementy z głównego poziomu ZIP-a. Nie dodawaj pomiędzy nimi
dodatkowego katalogu o nazwie archiwum i nie pomijaj `.rockbox` zaczynającego
się kropką. Nasz port ma osobną nazwę **Rockbox Accessible**; instalowanie
zwykłego `Rockbox` z katalogu PortMastera nie zainstaluje naszych dodatków.

### Najwygodniej: polska mowa już przy pierwszym uruchomieniu

Przed startem świeżo rozpakowanej aplikacji otwórz na komputerze:

```text
share/roms/ports/rockbox-accessible/.rockbox/config.cfg
```

Zmień **dwie istniejące linie** na:

```ini
lang: /.rockbox/langs/polski.lng
tts enabled: on
```

Zachowaj resztę pliku, w szczególności `volume: -25` i włączony skrót
dostępności. Zapisz zwykły tekst UTF-8 pod nazwą `config.cfg`, bez dopisku `.txt`.
To zmienia tylko konfigurację Twojej rozpakowanej instalacji. Oryginalny ZIP
ma nadal angielski interfejs i wyłączony Talkbox.

### Alternatywnie: włączenie po starcie

1. Uruchom **Ports → Rockbox Accessible**.
2. Po załadowaniu głównego menu trzy razy krótko naciśnij i puść **Select**.
   Zrób to szybko: przerwy między kliknięciami muszą mieścić się w oknie 300 ms.
   Nie przytrzymuj przycisku i nie używaj do tej sekwencji fizycznego F/Fn.
3. Talkbox włączy się po angielsku. Ponowna potrójna sekwencja go wyłączy.
4. W **Files / Pliki** przejdź do katalogu `rockbox-accessible` i otwórz
   `Accessible-Polish.cfg`, aby zaimportować polski profil. Możesz też wybrać
   polski w ustawieniach języka. Jeśli CFG jest ukryty, włącz pokazywanie
   wszystkich plików w ustawieniach widoku plików.

Jeżeli port nie pojawia się po kopiowaniu, w Knulli użyj **Start → Game Settings
→ Update Gamelists**. W Rockboxie do wybierania używaj na początku **krzyżaka**:
oba analogi są celowo nieprzypisane.

## 6. Domyślne sterowanie w Rockboxie

Tabela opisuje przyciski z napisami na obudowie. Skrypt startowy uwzględnia
mapowanie A/B i X/Y Knulli; pozostaw dodatkowy przełącznik zamiany przycisków
w opcjach tego portu w ustawieniu domyślnym. Fizyczne wejścia wymagają jeszcze
potwierdzenia na konsoli.

| Przycisk | Menu i przeglądarka | Ekran odtwarzania |
| --- | --- | --- |
| Krzyżak góra/dół | Poprzednia/następna pozycja | Głośniej/ciszej |
| Krzyżak lewo/prawo | Przewijanie list zależnie od ekranu | Krótko: poprzedni/następny utwór; przytrzymanie: przewijanie nagrania |
| A | Otwórz lub zatwierdź | Odtwarzanie/pauza; przytrzymanie zatrzymuje |
| B | Wstecz, np. katalog nadrzędny | Menu odtwarzania |
| X | Z przeglądarki do ekranu odtwarzania | Informacje o utworze |
| Y | Menu główne | Przeglądarka plików |
| Start, krótko | Menu kontekstowe | Menu kontekstowe |
| R1 | Szybkie ustawienia | Szybkie ustawienia; przytrzymanie: tempo/wysokość |
| L1 | Zależnie od ekranu | Akcja skrótu; przytrzymanie: zatrzymanie |
| Select trzy razy | Przełącz Talkbox / wybrane usługi dostępności | To samo |
| F/Fn/Guide, krótko | Blokada/odblokowanie klawiszy | To samo |
| Przytrzymanie F/Fn/Guide | Zamknięcie Rockboxa i powrót do Knulli, także podczas blokady | To samo |
| L2 + R2 razem | Blokada/odblokowanie klawiszy | To samo |
| Start + R2, przytrzymaj oba | Zakończenie aplikacji i powrót do Knulli | To samo |
| Oba analogi: kierunki i klik | Nieprzypisane, dopóki sam ich nie ustawisz | Osobny profil, również domyślnie nieprzypisany |
| Głośność +/− | Głośność Rockboxa; przyciski pozostają przypisywalne | To samo |
| Power | Usypianie/zasilanie obsługiwane przez Knulli | To samo |

Funkcje dodatków mogą mieć własne sterowanie. Nie każdy dodatek czytający surowe
przyciski korzysta ze wspólnego remapowania. **Potrójny Select jest skrótem
naszej aplikacji**, nie skrótem czytnika Knulli. Przycisk F/Fn na obudowie i
klawisz F na komputerze to dwie różne rzeczy.
Symulator używa F11 jako fizycznego F/Fn. Fn zamyka aplikację, nie konsolę.
Inny przycisk anuluje oczekującą samodzielną akcję Fn. Klawisze głośności mają
obsługę przez SDL i odczyt stanu wejścia Linuxa; Knulli może również reagować
na te systemowe klawisze. Rockbox nie przejmuje wejścia na wyłączność ani nie
zastępuje systemowej obsługi. Zachowanie sprzętu pozostaje do sprawdzenia.

### Wpisywanie tekstu w klawiaturze Rockboxa

Dotyczy np. SSID, hasła lub nazwy pliku; klawiatura Knulli ma własne zasady.

| Przycisk | Działanie |
| --- | --- |
| Krzyżak | Wybór znaku |
| A | Wpisanie wybranego znaku |
| Y | Usunięcie znaku przed kursorem |
| L1 / R1 | Przesunięcie kursora w tekście |
| X | Zmiana strony znaków |
| Start | Zakończenie i przyjęcie tekstu |
| B | Anulowanie wpisywania |

## 7. Przypisanie analogów i innych przycisków

Otwórz **Ustawienia → Ustawienia ogólne → System → Ustawienia przycisków
fizycznych**. Po angielsku: **Settings → General Settings → System →
Physical button settings**.

1. Wybierz **Akcje w interfejsie** albo **Akcje na ekranie odtwarzania**.
   Muzyka grająca w tle menu nie przełącza menu na profil odtwarzania.
2. Odszukaj np. **Lewy analog w górę, pojedyncze naciśnięcie** i otwórz pozycję A.
3. Wybierz działanie **Strzałka w górę**. Tak samo możesz osobno przypisać dół,
   lewo, prawo i klik każdego analoga.
4. Zmiana działa próbnie. **Potwierdź ją w ciągu 20 sekund**; anulowanie lub
   brak potwierdzenia przywróci wcześniejsze ustawienie.
5. Jeśli chcesz takiego samego przypisania także w odtwarzaniu, ustaw je również
   w drugim profilu. Sprawdź działanie przed dalszymi zmianami.

Każde dostępne wejście ma pojedyncze, podwójne, potrójne naciśnięcie i
przytrzymanie. Można wybrać także głośność, odczyt baterii, czasu, podsumowania,
menu lub uruchomienie wskazanego celu. Kierunek analoga jest wejściem cyfrowym;
nie przesuwa wskaźnika proporcjonalnie do wychylenia.

Menu nadrzędne pozwala ustawić czas przytrzymania, zresetować oba profile oraz
otworzyć przewodnik po sterowaniu. Reset przywraca nieprzypisane analogi i
potrójny Select oraz krótkie Fn do blokady i przytrzymanie Fn do zamknięcia
aplikacji. Starszy wiersz Fn z samymi ustawieniami systemowymi otrzymuje te
domyślne akcje; własne przypisania i całkowite wyłączenie Fn są zachowane.
Power pozostaje przyciskiem systemowym. F/Fn/Guide i przyciski
multimedialne są przypisywalne tylko wtedy, gdy system rzeczywiście je przekazuje.

## 8. Muzyka, mowa i ustawienia dostępności

Skopiuj swoje nagrania do wybranego katalogu, np. `share/Audio-Rockbox`.
W aplikacji otwórz **Pliki**, znajdź katalog i naciśnij A na nagraniu.
A na ekranie odtwarzania robi pauzę/wznawia; B lub Y pozwala wrócić do menu
albo plików. W menu można nawigować z mową, gdy muzyka gra w tle.
Fabryczne ustawienie przycisza muzykę podczas mowy.

Ustawienia czytnika są w **Ustawienia → Ustawienia ogólne → Dostępność →
Ustawienia Talkbox**. W **Ustawienia Mespeak** są parametry syntezy, np. język,
tempo, wysokość i głośność. Edytor przycisków jest w Systemie, nie tutaj.
Na RG35XX H nie ma menu eksploracji dotykowej.

Jeżeli jest cisza, sprawdź trzy niezależne miejsca: głośność systemu Knulli,
głośność Rockboxa oraz głośność Talkboxa. Sprawdź też aktualne wyjście audio.
Samo włączenie czytnika nie podnosi głośności i nie przełącza słuchawek.

## 9. Bluetooth, Wi-Fi, bateria, ekran i nośniki

W Rockboxie wejdź w **Ustawienia → Konsola** / **Settings → Console**.

- **System i bateria:** dostępny odczyt baterii oraz ustawienia jasności.
  Brak pomiaru jest zgłaszany jako niedostępność.
- **Bluetooth:** włącz radio, uruchom wyszukiwanie, włącz tryb parowania
  słuchawek, wybierz urządzenie i użyj dostępnych akcji parowania/łączenia.
  W razie problemu możesz najpierw sparować je w Knulli przez **Start →
  Controller & Bluetooth Settings**, używając ręcznego wyszukiwania.
- **Wyjście dźwięku:** wybierz właściwe wyjście, jeżeli usługa systemowa je
  udostępnia. Sparowanie, połączenie i skierowanie dźwięku na słuchawki to
  osobne etapy. Do pierwszej próby mowy najłatwiej użyć głośnika lub jacka.
- **Wi-Fi:** włączanie/wyłączanie, wyszukiwanie i wybór sieci lub wpisanie
  SSID/hasła, zgodnie z dostępnymi usługami systemu.
- **Karty pamięci i nośniki USB:** otwierają zamontowane nośniki. Rockbox nie
  formatuje kart ani nie zastępuje systemowej obsługi USB.

Systemowe parowanie opisuje [instrukcja Bluetooth Knulli](https://knulli.org/configure/bluetooth/).
Radio, słuchawki, bateria, jasność, usypianie, obie karty i USB wymagają jeszcze
sprawdzenia na RG35XX H. Na początek potwierdź lokalne odtwarzanie i mowę,
a dopiero potem zmieniaj radio lub wyjście audio.

## 10. Wyjście, aktualizowanie i odzyskanie ustawień

Przytrzymaj **Start + R2**, aż aplikacja wróci do Knulli. Dopiero potem
wyłącz system jego zwykłą opcją zamykania. Próby usypiania Powerem wykonuj
osobno; nie zakładaj jeszcze bezbłędnego wznowienia dźwięku.

Własne ustawienia są w `rockbox-accessible/.rockbox`, m.in. `config.cfg` i
`accessibility.cfg`. Przed aktualizacją zachowaj potrzebne ustawienia,
zakładki i wznowienie. Instaluj komplet nowego wydania: binarny Rockbox,
kodeki i dodatki muszą być zgodne. Ta generacja używa ABI dodatków `0xe008`.
Nie kopiuj dodatków stockowych ani starszej generacji do nowej paczki.

Nie usuwaj całego `.rockbox`, aby naprawić jedno przypisanie. Najpierw użyj
resetu w edytorze. Gdy nie da się wejść do menu, po zamknięciu aplikacji
zachowaj osobno `accessibility.cfg` i usuń go z aktywnego katalogu przez
przeniesienie, aby następny start użył fabrycznych przypisań. Zmiana dotyczy
Twojego profilu, nie konfiguracji Knulli.

## 11. Gdy coś nie działa

| Objaw | Co sprawdzić |
| --- | --- |
| Nie ma Rockbox Accessible w Ports | Właściwy `roms/ports`, oba elementy ZIP-a, brak dodatkowego katalogu, Update Gamelists |
| Start kończy się powrotem do Knulli | Kompletny katalog `.rockbox`, zainstalowany PortMaster, właściwa paczka ARM64 i `launch.log` |
| Komunikat o `control.txt` | Instalacja PortMastera; to jego plik, nie plik do samodzielnego wymyślenia |
| `Permission denied` dla pliku startowego/binarnego | Uprawnienia i opcje montowania; patrz polecenie poniżej |
| Brak opcji TTS w Knulli | Warunki z punktu 3; Talkbox aplikacji może nadal działać |
| Rockbox milczy | Potrójny Select po załadowaniu menu, `tts enabled: on`, głośności i wyjście audio |
| Analog nic nie robi | To ustawienie fabryczne; przypisz go w odpowiednim profilu |
| Zmieniono mapowanie, ale muzyka w tle go nie używa | Profil odtwarzania dotyczy aktywnego ekranu odtwarzania; menu korzysta z profilu interfejsu |
| A/B lub X/Y są zamienione | Uruchamiaj przez nasz skrypt i sprawdź dodatkową zamianę w opcjach portu Knulli |
| Słuchawki są połączone, ale dźwięk jest gdzie indziej | Systemowe wyjście audio, głośność słuchawek i menu Wyjście dźwięku |

Przy błędzie uprawnień, jeżeli używasz standardowej ścieżki, można przez SSH
**na konsoli** nadać wykonanie dokładnie tym dwóm plikom:

```sh
chmod +x "/userdata/roms/ports/Rockbox Accessible.sh" "/userdata/roms/ports/rockbox-accessible/rockbox"
```

[SSH w Knulli](https://knulli.org/configure/ssh/) włącza się w System Settings →
Services → SSH. Przy innej lokalizacji zmień ścieżki. Nie wykonuj tego
polecenia w PowerShellu na komputerze. Na nośniku bez linuksowych uprawnień
`chmod` może nie zmienić zachowania; potrzebne są właściwe opcje montowania.

Log aplikacji to `/userdata/roms/ports/rockbox-accessible/launch.log`.
Jeżeli błąd wystąpi przed odnalezieniem aplikacji lub PortMastera, log może
jeszcze nie powstać. Do zgłoszenia dopisz wersję Knulli, nazwę naszej paczki,
miejsce instalacji i działający/niedziałający przycisk lub etap.

## 12. Próba na komputerze i lista pierwszego testu

Symulator jest w `installfiles/simwindows-rg35xxh`; uruchom `rockboxui.exe`.
F trzy razy przełącza Talkbox. Strzałki to krzyżak, Enter/spacja A,
Backspace B, I to X, J to Y, G to Start, Q/E to L1/R1, Z/C to L2/R2,
a `+` i `-` regulują głośność. F1–F5 to kierunki góra/dół/lewo/prawo/klik
lewego analoga, F6–F10 prawego, F11 Guide, F12 pomoc.
Przytrzymanie G+C zamyka symulator. Do importu profilu polskiego skopiuj
`Accessible-Polish.cfg` do `simdisk` i otwórz go z Plików. Symulator nie
steruje radiem komputera i nie zastępuje próby na konsoli.

Przy pierwszym teście sprzętowym sprawdź kolejno: uruchomienie, mowę PL,
A/B/krzyżak, pauzę i przewijanie, zmianę przypisania jednego analoga,
reset, wyjście Start+R2, ponowny start z zapisanymi ustawieniami, a potem
słuchawki, Wi-Fi, baterię, jasność, TF2/USB i usypianie.

Więcej ustawień opisują [ogólny przewodnik portu](https://github.com/Pates2004/rockbox-accessible/blob/accessible/docs/ESPEAK-RG35XXH-PL.md)
i [edytor przycisków](https://github.com/Pates2004/rockbox-accessible/blob/accessible/docs/ACCESSIBILITY-BUTTONS-PL.md).
Ta instrukcja nie oznacza potwierdzenia sprzętu, dostępności całego Knulli,
PortMastera ani pełnej obsługi przez NVDA.
