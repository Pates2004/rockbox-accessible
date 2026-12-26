# Rockbox Accessible / Mespeak na RG35XX H

[English](ESPEAK-RG35XXH.md)

Pierwsza instalacja na Knulli: [instrukcja krok po kroku, mowa i pełne sterowanie](https://github.com/Pates2004/rockbox-accessible/blob/accessible/docs/RG35XXH-KNULLI-PL.md).

To eksperymentalna **aplikacja** uruchamiana przez PortMaster. Nie zastępuje
systemu, kernela ani bootloadera konsoli. Nadal wymaga prób na fizycznym
RG35XX H. Paczki Sans i HiBy są odrębnymi wydaniami.

## Instalacja i pierwszy start

Potrzebny jest 64-bitowy system Linux dla konsoli, PortMaster i SDL2. Głównym
wyborem integracji jest Knulli: aplikacja korzysta z jego usług Bluetooth,
Wi-Fi i dźwięku. ROCKNIX udostępnia alternatywne interfejsy NetworkManager/BlueZ.
Ograniczenia pozostałych systemów są opisane poniżej. Sam moduł Bluetooth
w konsoli nie oznacza obsługi dźwięku Bluetooth w każdym systemie.

Rozpakuj ZIP instalacyjny do katalogu `ports` używanego przez PortMaster.
Zachowaj obok siebie `Rockbox Accessible.sh` i katalog `rockbox-accessible`.
Uruchom **Rockbox Accessible** z menu portów. Nazwa i katalog są inne niż
w istniejącym porcie Rockboksa, więc można celowo zachować obie aplikacje.

Niektóre systemy rozdzielają skrypty startowe i dane portów. W muOS umieść
skrypt w `roms/PORTS` na karcie, a katalog `rockbox-accessible` w jej katalogu
`ports`. Sprawdzane są oba gniazda kart. Układ przenośny z oboma elementami
obok siebie również działa, jeżeli menu systemu pokazuje ten katalog.

Nowa paczka ma język angielski, wyłączony Talkbox i włączony skrót dostępności.
Naciśnij **Select trzy razy**, żeby przełączyć Talkbox. Fizyczny Power pozostaje
do obsługi usypiania i zasilania przez system konsoli. To skrót RG35XX H;
dotychczasowe profile Sans i HiBy zachowują swój skrót na Power. Ustawień dotyku
nie ma. Opcjonalny `Accessible-Polish.cfg` można zaimportować przez Pliki.
W paczce konsoli jest obok aplikacji — przejdź do tego katalogu.
W symulatorze Windows najpierw skopiuj dostarczony CFG do `simdisk`:
włącza polski Talkbox i zachowuje trzykrotny Select.

Ustawienia, bazy, logi i dane pluginów są przy pliku `rockbox`, w `.rockbox`.
Domyślny katalog playlist to `.rockbox/Playlists`; `launch.log` również jest
w katalogu aplikacji. Przy aktualizacji zachowaj potrzebne ustawienia, zakładki
i wznowienie. Nie nadpisuj bez sprawdzenia używanego profilu.

## Sterowanie

| Przycisk konsoli | Główne działanie | Klawisz symulatora Windows |
| --- | --- | --- |
| Krzyżak | Listy; utwory i przewijanie podczas odtwarzania | Strzałki |
| A | Zatwierdzanie; odtwarzanie/pauza | Enter lub spacja |
| B | Wstecz; menu odtwarzania | Backspace |
| X | Ekran odtwarzania / informacje o utworze | I |
| Y | Menu główne / przeglądarka plików | J |
| Start | Menu kontekstowe | G |
| Select trzy razy | Przełączenie grupy usług dostępności | F trzy razy |
| L1 | Skrót; przytrzymanie zatrzymuje odtwarzanie | Q |
| R1 | Szybkie ustawienia; przytrzymanie otwiera tempo/wysokość | E |
| F/Fn/Guide, krótko | Blokada/odblokowanie klawiszy | F11 |
| Przytrzymanie F/Fn/Guide | Zamknięcie Rockboxa i powrót do systemu konsoli | Przytrzymanie F11 |
| Głośność +/− | Głośność Rockboxa; oba przyciski pozostają przypisywalne | + / −; klawisze multimedialne głośności |
| L2 + R2 | Blokada klawiszy | Z + C |
| Przytrzymanie Start + R2 | Wyjście z aplikacji | Przytrzymanie G + C |

Góra/dół również zmienia głośność podczas odtwarzania. Linux odczytuje stan
dostępnych klawiszy głośności także wtedy, gdy SDL nie przekazuje klawiszy
multimedialnych. Powtórne zgłoszenie przez SDL nie dodaje drugiego naciśnięcia
w aplikacji. Rockbox nie przejmuje wejścia na wyłączność ani nie zmienia obsługi
w CFW, więc system może również zmieniać własną głośność lub obsługiwać skróty
jasności. Fizyczny Power nadal należy do systemu.

Obie akcje Fn są przypisywalne w obu profilach. Krótkie Fn blokuje klawisze;
samo nie włącza kurtyny ekranu. Przytrzymanie zamyka aplikację także podczas
blokady, bez dodatkowej krótkiej akcji po puszczeniu. Inny przycisk anuluje
oczekującą samodzielną akcję Fn. Stare kombinacje blokady i wyjścia pozostają
zapasowe. Wcześniejsze wiersze Fn z samymi ustawieniami systemowymi otrzymują
nowe domyślne akcje; własne przypisania i całkowite wyłączenie Fn są zachowane.
Domyślne systemowe akcje Fn działają też od razu po edycji. Nieprzypisany
wyłącza daną akcję głośności w Rockboxie, ale nie reakcję samego CFW.
Dodatki mogą mieć własne sterowanie. Fizyczne klawisze, usypianie/wznawianie
i przyciski słuchawek nadal wymagają prób na konsoli.


Pełny wspólny edytor jest w System → Ustawienia przycisków fizycznych. Oba analogi są początkowo nieprzypisane. Wszystkie wejścia i odpowiedniki F1–F11 w Windows opisano w [ustawieniach przycisków](ACCESSIBILITY-BUTTONS-PL.md).

## Menu Konsola i usługi systemowe

Wejdź w **Ustawienia -> Konsola**. Listy korzystają ze wspólnych odczytywanych
etykiet i indeksów pozycji.

- **System i bateria:** dostępny rzeczywisty procent baterii, jasność i nazwa
  systemu. Brak lub błąd pomiaru oznacza niedostępność, a nie fikcyjne 0%.
  Dostępny BatteryPlus (`/tmp/battery.percent`) ma pierwszeństwo, zgodnie ze
  skalibrowanym wskazaniem Knulli. Chwilowo pusty lub błędny zapis zachowuje
  ostatnią poprawną próbkę; bez tego źródła odczytywany jest procent baterii
  systemowej z sysfs. Rockbox nie dodaje własnej kalibracji ani stałej poprawki.
- **Bluetooth:** stan i zasilanie, wyszukiwanie, wybór urządzenia, łączenie,
  rozłączanie, parowanie/zaufanie i potwierdzane usuwanie. Agent NoInputNoOutput
  obsługuje zgodne słuchawki; urządzenia wymagające wpisania PIN-u lub dodatkowego
  potwierdzenia mogą wymagać interfejsu systemu. Odczyty BlueZ/HCI i stan usługi
  nie zastępują prób rzeczywistego radia.
- **Wi-Fi:** włączanie/wyłączanie, odczyt stanu, wybór znalezionej sieci albo
  wpisanie ukrytego SSID i hasła. Łączenie obsługują pomocniki Knulli/Batocera
  oraz NetworkManager. Sam zapasowy interfejs ConnMan zapewnia obecnie odczyt
  stanu i włączanie/wyłączanie radia. Dostępność usług jest sprawdzana na bieżąco.
- **Wyjście dźwięku:** lista wyjść systemowych i wybór odsłuchu. Zgodny serwer
  PulseAudio pozwala przenieść grający strumień tej aplikacji, z muzyką
  i Talkboxem. Wersja natywna preferuje działający backend PulseAudio SDL, jeśli
  nie wskazano innego sterownika; zachowuje zwykły mechanizm zapasowy SDL.
  Sterowniki głośników, jacka i dźwięku USB/Bluetooth zapewnia system.
- **Karty pamięci i nośniki USB:** przeglądanie zamontowanych partycji obu
  gniazd microSD i USB. Aplikacja nie partycjonuje, nie przemontowuje ani nie
  udostępnia kart komputerowi jako USB mass storage. Tryb USB i bezpieczne
  odłączanie należą do systemu konsoli.

Jasność i przyciemnianie korzystają ze standardowego sysfs podświetlenia,
interfejsu jądra H700 `/dev/disp` albo starszego interfejsu diagnostycznego.
Zwykłe zamknięcie przywraca początkową surową wartość jasności. Przy braku sysfs
launcher na Knulli korzysta też z polecenia `brightness` z limitem czasu,
aby odtworzyć jasność po sygnale kończącym aplikację. Odcięcie zasilania lub
zabicie samego launchera nie gwarantuje przywrócenia jasności.

## Buforowanie mowy, 25 grudnia 2026

Alpha6 składa małe porcje syntezy w ramki PCM i przygotowuje dwa początkowe
bufory miksera przed rozpoczęciem odtwarzania na systemie hostującym. Ostatnia
niepełna ramka jest wypuszczana po zakończeniu wypowiedzi, także krótkiej.
Zachowano pauzę, anulowanie i ochronę oczekujących próbek przed przedwczesnym
zakończeniem kanału. Silnik, parametry mowy i wybór sterownika OS są zgodne
z dotychczasową integracją.

Test rzeczywistej kolejki i miksera odtworzył niezamierzoną przerwę 1408 ramek
przy 44,1 kHz w poprzedniej ścieżce. Po poprawce próbki są zachowane bez przerw
wewnątrz sygnału dla sprawdzonych porcji i częstotliwości. Kontrolowany DSP
potwierdza zachowanie kodu, ale nie dowodzi, że każde przerywanie na konsoli
ma tę samą przyczynę. Nadal potrzebny jest odsłuch sprzętowy i ewentualny
pomiar czasów PipeWire lub sterownika.

## Przegląd oprogramowania, 14 grudnia 2026

Alpha3 dodaje obsługę wyświetlacza H700, testy wielokrotnego wygaszania i
wybudzania, błędów zapisu oraz przywracania jasności po zamknięciu i sygnale.
Próby uruchamiają rzeczywisty kod C i launchera na odizolowanych danych;
nie sterują fizycznym sprzętem konsoli.

Przeniesiono dwie poprawki z aktualnego Rockboksa: unieważnienie wskaźnika
metadanych przed zwolnieniem bufora audio
([18d21274, Marcin Bukat](https://github.com/Rockbox/rockbox/commit/18d21274e44934a09e94bd650315dd3d36514cfc))
oraz zapobieganie dzieleniu przez zero, gdy utwory kolejki znikną podczas
losowego dodawania
([e9d0a216, Michael Giacomelli](https://github.com/Rockbox/rockbox/commit/e9d0a216050241911808052d9c6caad5948d8184)).
Baza nadal ma numer `0ed3734e`: to wybrane poprawki, a nie pełne scalenie z
upstream master. Mespeak, profile dostępności i ABI dodatków `0xe008` zachowują
zgodność. W tym przeglądzie nie przebudowano dotychczasowych wydań Sans i HiBy.

| Funkcja | Co sprawdzono | Co wymaga konsoli |
| --- | --- | --- |
| Bluetooth/Wi-Fi | Rzeczywiste funkcje menu, awarie usług, odczyt stanu i potwierdzanie połączenia; aktualne helpery Knulli | Zasięg, parowanie i dźwięk, uśpienie oraz wznowienie |
| Oba sloty SD i pamięci USB | Rzeczywisty parser montowań, ścieżki ze spacjami, brak wpisów i filtrowanie duplikatów | Montowanie przez CFW, formaty kart, podłączanie i bezpieczne odłączanie |
| Jack/głośniki/Bluetooth/audio USB | Kierowanie własnego strumienia audio i błędy usług; sterowniki dostarcza system | Odsłuch, przełączanie jacka, zgodność DAC-ów USB i opóźnienie |
| Jasność i bateria | Rzeczywiste backendy, zakresy i błędy, wygaszanie/wybudzanie oraz przywracanie | Zachowanie panelu, uprawnienia, odczyty baterii i pobór energii |
| Klawiatura/pad USB | Mapowanie klawiszy i cykl kontrolera SDL | Fizyczne akcesoria; obecnie port używa jednego kontrolera SDL naraz, zwykle wbudowanego |

Knulli opisuje [audio Bluetooth](https://knulli.org/configure/bluetooth/),
[konfigurację drugiej karty](https://knulli.org/play/add-games/second-sd-card/)
i [obsługę audio USB](https://github.com/knulli-cfw/distribution/blob/knulli-main/knulli-Changelog.md).
Są to możliwości systemu; nie potwierdzają działania każdego akcesorium z aplikacją.

| System | Przewidziana integracja | Ograniczenia |
| --- | --- | --- |
| Knulli | `knulli-*` / zgodne `batocera-*`, BlueZ/HCI, PulseAudio | Główny cel; sprzęt i dostępność menu systemu nadal niesprawdzone |
| ROCKNIX | `rocknix-bluetooth`, BlueZ, `nmcli`, serwer zgodny z PulseAudio | Zależne od wersji i usług; sprzęt niesprawdzony |
| muOS / MustardOS | Kanoniczne ścieżki `MUOS/PortMaster`; BlueZ i pomocnik startowy; nośniki, podświetlenie i tymczasowa zmiana ustawień bezczynności | Własna usługa profili Wi-Fi nie jest jeszcze zintegrowana; wybór wyjścia przy samym natywnym PipeWire wymaga menu systemu, chyba że jest usługa zgodna z PulseAudio |
| 64-bitowy Stock OS Mod | Zainstalowany społecznościowy adapter PortMastera, odziedziczony katalog sterowania i standardowe interfejsy Linuksa | Warunkowa ścieżka uruchomienia; biblioteki, obraz, dźwięk i radia wymagają prób na urządzeniu |
| NextUI H700 | Społecznościowy pakiet PortMaster H700, `/PortMaster` lub odziedziczony katalog sterowania; standardowy interfejs kontrolera | Wymaga zgodnego środowiska 64-bitowego i aktualnego pakietu H700; RG35XX H i usługi systemowe są niesprawdzone |
| MinUI / starszy 32-bitowy Stock / inny system | Brak zweryfikowanej gotowej ścieżki uruchomienia | Sam 64-bitowy kernel nie zapewnia potrzebnego 64-bitowego loadera i bibliotek SDL2 |

### Przegląd zgodności z systemami, 2026-12-10

Oficjalna [lista urządzeń PortMastera](https://portmaster.games/supported-devices)
wymienia Knulli, ROCKNIX i muOS dla RG35XX H. Skrypt startowy uwzględnia
odziedziczone `controlfolder` / `PORTMASTER_HOME`, katalog `/PortMaster`
oraz ścieżki muOS na obu kartach. Deklaruje też `GAMEDIR` w postaci rozpoznawanej
przez adapter NextUI. Testy komputera sprawdzają te układy uruchamiania,
mapowanie kontrolera, zamykanie aplikacji i przywracanie tymczasowych ustawień;
nie emulują całego systemu konsoli.

[ROCKNIX dokumentuje dźwięk Bluetooth i kontrolery](https://rocknix.org/devices/anbernic/rg35xx-h/).
Aktualny [MustardOS dokumentuje parowanie Bluetooth](https://muos.dev/tour/modules/muxbtall),
ale jego własne profile sieciowe i natywne sterowanie PipeWire różnią się od
NetworkManager/ConnMan i PulseAudio. Aplikacja nie zgłasza niedostępnego
interfejsu jako udanego połączenia ani zmiany wyjścia.

[Stock OS Mod](https://github.com/cbepx-me/Anbernic-H700-RG-xx-StockOS-Modification)
wskazuje osobną społecznościową wersję PortMastera.
[Pakiet PortMaster H700 dla NextUI](https://github.com/Logarythms/nextui-portmaster-h700)
wymaga NextUI rc11 lub nowszego, a jego autor wyraźnie pozostawia pozostałe
modele H700, w tym RG35XX H, bez weryfikacji. MinUI i starszy Stock mogą mieć
32-bitowe biblioteki systemowe; ta aplikacja AArch64 jest 64-bitowa.

Nie potwierdzono czytnika ekranu w menu Knulli. Talkbox w Rockboxie nie dowodzi
dostępności uruchamiania konsoli, jej systemu ani PortMastera. Symulator Windows
nie steruje Bluetooth, Wi-Fi ani podświetleniem komputera.

## Kompilacja

Zacznij od [ogólnych zależności i instrukcji źródeł](BUILD-ACCESSIBLE-PL.md).
Dokładne źródła i dane Mespeak r49 są w repozytorium; nie potrzeba osobnego
checkoutu eSpeaka. W Linux/WSL:

```sh
python3 -B tools/prepare_rg35xxh_toolchain.py
python3 -B tools/build_espeak_rg35xxh.py --allow-experimental-espeak --jobs 4
```

Przypięte lokalne SDK GNU8/AArch64 korzysta z bazy glibc2.28 i danych linkowania
SDL2 ze zweryfikowanych pakietów Debiana. Nie instaluje pakietów systemowych
i nie uruchamia ich skryptów instalacyjnych. Logi i materiały kompilacji są
w centralnym Workspace; nowy ZIP oraz odpowiadające mu źródła trafiają do
`installfiles/rg35xxh`. Istniejące wydanie nie jest po cichu zastępowane.
Przed budową wydania źródła muszą być zatwierdzone w Git i niezmienione.

SDK ma nagłówki różniące się tylko wielkością liter. Na NTFS pomocnik odmawia
rozpakowania do katalogów bez rozróżniania liter i wskazuje wymagane ścieżki.
Właściwość trzeba włączyć dla **pustych**, własnych katalogów SDK, w razie potrzeby
w PowerShellu administratora. Nie zmieniaj ustawień całego dysku ani WSL.
Jeśli wcześniejszy ekstraktor połączył nagłówki, zachowaj i wymień odpowiednie
katalogi przed ponownym rozpakowaniem. Nadal sprawdzane są dokładne bajty
wszystkich plików wobec zweryfikowanych archiwów.

Dla symulatora Windows przygotuj SDK opisane w ogólnej instrukcji i wykonaj:

```sh
python3 -B tools/build_espeak_simulator.py --target rg35xxh --allow-experimental-espeak --jobs 4
```

Symulator trafia do `installfiles/simwindows-rg35xxh`. Jawna flaga eksperymentalna
pozostaje wymagana do akceptacji sprzętu. Wyniki można zgłaszać jako
[issue](https://github.com/Pates2004/rockbox-accessible/issues) lub
[pull request](https://github.com/Pates2004/rockbox-accessible/pulls).

## Podstawa portu

Wykorzystano informacje z [portu IncognitoMan](https://github.com/IncognitoMan/rockbox/tree/2cd1af5ade2f2e345e1d260511834add9400a519),
[paczki PortMaster](https://github.com/PortsMaster/PortMaster-New/tree/215135118e37a98ba2549b1574867c806f31e02d/ports/rockbox)
i [usług Knulli](https://github.com/knulli-cfw/knulli-linux/tree/57afa662009641d181f57241bcc480119b131530).
Podstawą sterowania pluginów pozostaje istniejąca mapa RG Nano autorstwa
Hairo R. Careli. Wspólny Talkbox/Mespeak pozostaje niezależny od konsoli.
