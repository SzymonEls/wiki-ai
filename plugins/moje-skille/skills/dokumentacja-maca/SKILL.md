---
name: dokumentacja-maca
description: Prowadzi w wiki (konektor Wiki AI) jedną stronę Systemy/macbook z dokumentacją MacBooka użytkownika - dopisuje do niej nowe modyfikacje i aktualizuje opisy tych, które się zmieniły. Użyj go zawsze, gdy w rozmowie powstaje, zmienia się lub znika coś customowego w systemie - skrypt lub komenda w ~/.local/bin, alias gita lub powłoki (np. git tidy), przycisk albo Szybka czynność w Finderze, skrót, automatyzacja, LaunchAgent, synchronizacja, wpis w .zshrc, zmiana ustawień systemu lub konfiguracji narzędzia - nawet jeśli użytkownik nie prosi o dokumentację ani nie wspomina o wiki. Użyj go też, gdy pyta, jak działa lub gdzie leży taka rzecz. Nie służy do kodu w repozytoriach projektów, serwera ani materiałów ze studiów.
---

# Dokumentacja Maca

Strona `Systemy/macbook` w wiki ma pozwolić po pół roku odpowiedzieć na pytania: co to jest, gdzie leży, jak to uruchomić i co się zepsuje przy zmianie. Opisuje stan obecny, a nie historię prac.

Jeśli narzędzia wiki są niedostępne, powiedz o tym i podaj gotowy fragment do wklejenia.

## Jedna strona, zawsze aktualna

Wszystko trafia na istniejącą stronę `Systemy/macbook`. Nie twórz osobnej strony ani notatki dla każdej zmiany.

- **Nowa rzecz** (np. nowy skrypt): dopisz jej sekcję, a przy komendzie także wiersz w tabeli.
- **Zmiana czegoś, co już jest opisane:** popraw istniejący opis tak, żeby zgadzał się ze stanem po zmianie. Nie dopisuj obok drugiej wersji ani notki „zmieniono…”; starsze wersje strony są w historii wiki.
- **Usunięcie:** usuń sekcję, wiersz w tabeli i wzmianki w innych miejscach, także w TODO.
- **Zmiana czegoś, czego na stronie brakuje:** opisz to w całości, a nie tylko samą zmianę.

Reszty strony nie ruszaj.

## Kiedy zapisywać

Dokumentacja jest ostatnim krokiem każdej własnej zmiany w systemie. Najpierw zrób to, o co prosi użytkownik, i sprawdź, że działa, a potem w tej samej rozmowie zaktualizuj stronę bez osobnej prośby. Dzięki temu nic nie zostaje na Macu bez opisu. Jeśli użytkownik nie chce czegoś zapisywać, pomiń ten krok.

Zapisuj to, co zostaje w systemie i co trzeba będzie kiedyś zrozumieć, poprawić lub odtworzyć na nowym Macu: skrypty, aliasy, przyciski w Finderze, automatyzacje, zmienione ustawienia. Pomijaj jednorazowe polecenia, pliki tymczasowe i nieudane próby.

## Pytanie o coś na Macu

Przeczytaj stronę przez `read` i odpowiedz na jej podstawie. Jeśli masz dostęp do Maca, a odpowiedź zależy od szczegółu, sprawdź go w pliku. Gdy strona mówi co innego niż plik, powiedz to i zaproponuj poprawkę.

## Zapisywanie zmian

1. **Przeczytaj stronę** w całości przez `read`, żeby nie dopisać drugi raz tego samego i zachować jej układ.
2. **Ustal fakty u źródła.** Z dostępem do Maca (Claude Code) czytaj sam skrypt, alias i konfigurację, zamiast opisywać z pamięci lub z rozmowy. Bez dostępu (zwykły czat) opieraj się na tym, co podał użytkownik, i zapytaj o brakujące rzeczy. Nie zgaduj; nieznane oznacz `_(uzupełnić: czego brakuje)_`.
3. **Dopisz, zaktualizuj albo usuń** odpowiedni fragment przez `edit_page`, według zasad wyżej.
4. **Sprawdź zapis**: ścieżki istnieją, przykłady zgadzają się z opcjami skryptu, tabela zgadza się z sekcjami. Jeśli przejrzałeś na Macu wszystko, co opisuje strona, zaktualizuj datę „Sprawdzono z Makiem”; po zmianie jednej sekcji zostaw ją bez zmian.
5. **Napisz krótko**, co dopisałeś, zaktualizowałeś lub usunąłeś na stronie i czego nie udało się sprawdzić.

Nie uruchamiaj skryptów tylko po to, by je opisać, bo mogą coś wysłać lub usunąć. Wystarczy kod, a w razie potrzeby tryb próbny (`test`, `--dry-run`), jeśli z kodu wynika, że niczego nie zmienia.

## Sekrety

Haseł, tokenów i kluczy nigdy nie zapisuj w wiki. Zapisz tylko, w którym pliku leżą, jakie nazwy mają zmienne i skąd wziąć nowe, z dopiskiem „⚠ sekret, nie commitować”. Plików z sekretami nie otwieraj: nazwy zmiennych znajdziesz w skrypcie, który je czyta. Dotyczy to też adresów z tokenem w środku.

## Układ strony

- data ostatniego sprawdzenia
- sekcje tematyczne (np. Szybkie czynności Findera, Własne komendy CLI), a na początku komend tabela: Komenda, Plik, Opis
- sekcja `###` dla każdej komendy lub systemu
- `## TODO` na końcu: tylko rzeczy do zrobienia; zrobione usuwaj

Sekcja komendy według wzoru, z pominięciem tego, co nie dotyczy:

````markdown
### nazwa (skąd → dokąd)

Co robi i po co, w 1-3 zdaniach. Uruchamiany ręcznie czy automatycznie. Czy coś usuwa lub nadpisuje.

- Zasady działania, których nie widać po nazwie, i powody nietypowych decyzji.
- Konfiguracja: `~/.config/...` (⚠ sekret, nie commitować)
- Log: `~/Library/Logs/....log`
- Zależności i co poprawić przy przenoszeniu.

```bash
nazwa test     # dry-run
nazwa          # uruchomienie
```
````

Przykład, `git tidy`:

````markdown
### git tidy

Usuwa lokalne branche, których branch zdalny został usunięty, ale tylko wtedy, gdy wszystkie ich commity są już na zdalnym repo. Branch z niewypchniętymi commitami zostaje. Uruchamiany ręcznie.

- Skrypt: `~/.local/bin/git-tidy-branches`
- Alias: `~/.gitconfig`, sekcja `[alias]`. Przy przenoszeniu skryptu trzeba poprawić alias.
- `--all` przechodzi po repozytoriach w `~/Documents/GitHub` (inny folder: zmienna `GIT_TIDY_ROOT`).

```bash
git tidy --dry-run        # tylko pokaż
git tidy                  # bieżące repo
git tidy --all            # wszystkie repo
```
````

Przy przycisku w Finderze lub innej automatyzacji zamiast poleceń podaj, gdzie się ją klika, w którym pliku leży (np. `~/Library/Services/Open in VS Code.workflow`) i jakie polecenie wykonuje. Przy zmianie ustawień podaj też, jak ją cofnąć.

Przy kilku plikach zamiast listy użyj tabeli „Co / Gdzie”. Ścieżki pisz od `~`. Nie wklejaj całych skryptów, bo kopia szybko się zestarzeje; wystarczy ścieżka i opis.

Gdy sekcja urośnie tak, że utrudnia czytanie reszty, zaproponuj osobną stronę w `Systemy/` i zostaw link `[[nazwa strony]]`. Jeśli strony `Systemy/macbook` nie ma, sprawdź przez `search`, czy nie została przeniesiona, i dopiero wtedy utwórz ją przez `write_page` w tym układzie, z opisem i tagami.
