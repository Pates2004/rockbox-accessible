# Shared stability and dictionary review / przegląd stabilności i słownika

## English

The December review integrates five focused upstream corrections while keeping
the existing Talkbox, Mespeak and control-editor changes. This is selective
integration on the existing Rockbox base, rather than a full upstream merge.

- Buffer allocation now subtracts each free block's header from its advertised
  payload capacity. Previously a fragmented pool could promise a largest
  allocation that did not actually fit, including the audio-buffer allocation.
  [Upstream correction by Ciro Iriarte, credit AnthonyF](https://github.com/Rockbox/rockbox/commit/df95338515cd92b10b7f2fc6e9e3fe6e00e2961f).
- Database indexing checks the index, lookup array and estimated tag storage
  before clearing the lookup array. A large library with little free memory
  could previously write beyond its commit buffer before checking capacity.
  [Upstream correction by Marcin Bukat](https://github.com/Rockbox/rockbox/commit/406411b1e40931c83a263a382f5b7bac43bb8102).
- Loading custom battery-voltage curves copies every byte of the short-value
  arrays. Previously the element count was incorrectly used as a byte count.
  [Upstream correction by Solomon Peachy](https://github.com/Rockbox/rockbox/commit/83527df11d668f03a4a1f660905898b873abcecc).
- Folder shortcuts created in the interface use the same path normalization as
  shortcuts read from disk. Appending a trailing slash also requires space for
  its terminating zero. [Upstream correction by Christian Soffke](https://github.com/Rockbox/rockbox/commit/f4ee5f54fe60e55efabab1738915e32fce4989be).
- File-type shortcut icons accept icon zero, which is the audio-file icon.
  [Upstream correction by Christian Soffke](https://github.com/Rockbox/rockbox/commit/eb6dc4286fcf09eea29041eec2674a4cf6dd2589).

The owner's supplied Polish dictionary update changes only `pl_rules` and
`pl_dict`. The complete 418-file delivery remains Mespeak r49; its engine and
phoneme tables are unchanged. Provenance manifests preserve the exact supplied
bytes and the earlier dictionary history. The supplied rules keep a separate
vowel in the added `kreuje` and `nauszny` word families.

`tools/tests/test_upstream_core_fixes.py` executes the affected C functions or
their declared allocation/parser projections, including old-code controls.
The host regression suite passed 147 tests. Those tests do not establish
physical player, radio, storage, display or battery behavior.

## Polski

Przegląd grudniowy włącza pięć konkretnych poprawek z Rockboxa i zachowuje nasze
zmiany Talkboxa, Mespeaka oraz edytora sterowania. Rdzeń pozostaje na obecnej
bazie z selektywnie dodanymi poprawkami.

- Alokator pamięci prawidłowo odejmuje nagłówek bloku. Wcześniej mógł zgłaszać
  wolną przestrzeń, w której żądana alokacja faktycznie się nie mieściła.
- Budowanie bazy muzycznej sprawdza zapas pamięci przed zerowaniem tablicy
  pomocniczej. Duża biblioteka i mała ilość pamięci mogły powodować zapis poza
  przydzielonym buforem.
- Wczytywanie własnych krzywych napięcia baterii kopiuje całe tablice, zamiast
  traktować liczbę elementów jako liczbę bajtów.
- Skróty do katalogów zachowują się jednakowo po utworzeniu i ponownym
  uruchomieniu. Dodanie końcowego ukośnika nie wychodzi poza bufor ścieżki.
- Skróty do plików dźwiękowych prawidłowo pokazują ikonę o numerze zero.

Powyższe odnośniki wskazują oryginalne poprawki i autorów. Nowy polski słownik
od właściciela zmienia wyłącznie `pl_rules` i `pl_dict`; silnik Mespeak r49 oraz
tabele fonemów pozostają te same. Manifesty zapisują dokładne bajty dostawy i
historię poprzednich słowników. Dodane reguły dotyczą rodzin słów „kreuje” oraz
„nauszny”. Są wspólne dla przyszłych kompilacji wszystkich urządzeń.

Testy C odtwarzają znalezione błędy i sprawdzają poprawki oraz warianty brzegowe.
Przeszło 147 testów hosta. Wynik nie zastępuje prób na fizycznych odtwarzaczach.
