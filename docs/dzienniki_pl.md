# Czy pięć ocen wystarczy, żeby poznać człowieka?

**W tej próbie dostrojenie pola poprawiło prognozy u jednej osoby na sześć.** U pozostałych pięciu błąd wzrósł. Przy progu 0,5 pole wspólne i dostrojone przewidziały, że każda sytuacja się spodoba i każda propozycja zostanie przyjęta. Pominęły wszystkie 25 negatywnych ocen i wszystkie 10 odmów.

Chcieliśmy sprawdzić, czy NPC może odziedziczyć coś po innych ludziach, a po kilku doświadczeniach inaczej potraktować sytuację, której nigdy wcześniej nie spotkał. Próbę przeprowadziliśmy na opisach spacerów, lektur, wizyt, posiłków i podróży. Osobno oceniliśmy przewidywanie upodobań i faktycznych decyzji.

## Dwie wizyty Frances Burney

3 sierpnia 1786 roku Burney zgodziła się przyjąć dwie kobiety na herbacie. Ucieszyło ją, że w swoim pokoju będzie mogła przyjmować gości. Dziewięć dni później odmówiła powrotu do towarzystwa, w którym poczuła się zlekceważona. [Dziennik Frances Burney, wpisy z 3 i 12 sierpnia](https://www.gutenberg.org/cache/epub/5826/pg5826-images.html).

| Sytuacja | Wspólne pole | Po 5 ocenach | W dzienniku |
| --- | ---: | ---: | --- |
| Wizyta przy herbacie u siebie | 0,697 | 0,830 | Zgoda |
| Powrót do gości w cudzym domu | 0,665 | 0,806 | Odmowa |

Skala 0–1 oznacza siłę poparcia dla reakcji pozytywnej. Wynik powyżej 0,5 daje „tak”. To wartości modelu bez kalibracji prawdopodobieństwa.

Pierwsze pięć ocen Burney było pozytywnych. Wśród nich znalazła się radość z możliwości przyjmowania przyjaciół. Dostrojenie zwiększyło poparcie dla **obu** wizyt. Przy drugiej model dostał jedynie opis propozycji powrotu do reszty gości. W naszej krótkiej parafrazie zabrakło wcześniejszego chłodnego przyjęcia. Nie umiemy tu rozdzielić błędu modelu od straty informacji przy opisie sceny.

Dla silnika ważne jest rozróżnienie między ogólną sympatią do wizyt a pamięcią o tym, jak **ci konkretni ludzie przed chwilą** potraktowali postać. Podobnie w przypadku podejrzanego wina upodobanie do trunku i skojarzenie zapachu z wcześniejszą chorobą mogą działać w przeciwnych kierunkach. Wynik próby z dziennikami nie przesądza, czy NPC potrafiłby taki konflikt rozstrzygnąć.

## Jak odtworzyliśmy kolejność doświadczeń

Z pięciu dzienników i jednego zbioru listów wybraliśmy 127 datowanych obserwacji. AI wybrała i sparafrazowała fragmenty, znając także ich zakończenia. Każdy rekord zawiera osobno angielski opis sytuacji, rodzaj reakcji, jej znak oraz uzasadnienie. Data wskazuje wpis lub list, czasem opisujący zdarzenie wcześniejsze. Zbiór zawiera też oceny i decyzje podejmowane wspólnie.

| Źródło | Wpisy | Oceny w teście | Decyzje w teście |
| --- | ---: | ---: | ---: |
| [Jane Austen, listy](https://www.gutenberg.org/files/42078/42078-h/42078-h.htm) | 19 | 5 | 0 |
| [Frances Burney](https://www.gutenberg.org/cache/epub/5826/pg5826-images.html) | 22 | 12 | 5 |
| [John Evelyn](https://www.gutenberg.org/files/41218/41218-h/41218-h.htm) | 20 | 9 | 5 |
| [Samuel Pepys, część pierwsza](https://www.gutenberg.org/cache/epub/4131/pg4131-images.html) i [druga](https://www.gutenberg.org/cache/epub/4126/pg4126-images.html) | 24 | 19 | 0 |
| [Walter Scott](https://www.gutenberg.org/files/14860/14860-h/14860-h.htm) | 24 | 11 | 8 |
| [Dorothy Wordsworth](https://www.gutenberg.org/files/42856/42856-h/42856-h.htm) | 18 | 12 | 1 |
| **Razem** | **127** | **68** | **19** |

1. **Przestrzeń przed grą.** Zamrożony MiniLM zamienił 127 opisów na wektory o 384 wymiarach. Model nie otrzymał osobnych osi „ryzyko”, „towarzyskość” czy „zaufanie”. Nie podaliśmy mu też autora jako cechy, daty, znaku, rodzaju reakcji ani uzasadnienia. Obecność wektora w indeksie nie oznacza, że NPC pamięta wynik.
2. **Wspólne pole.** W każdej z sześciu prób odkładaliśmy jednego autora. Oceny pozostałej piątki wyznaczały wartości pola. Na tej piątce dobieraliśmy zasięg podobieństwa, kolejno pomijając jeszcze jedną osobę do walidacji. Badany autor nie brał udziału w doborze. To sprawdzian przenoszenia wiedzy między ludźmi, bez wymogu zgodności epok.
3. **Indywidualne różnice.** Zestawiliśmy pierwsze pięć ocen odłożonej osoby z tym, co przewidywało wspólne pole. Drugie pole interpolowało różnice. Do oceny wspólnej dodawaliśmy połowę przewidywanej różnicy dla nowej sytuacji. To model preferencji, bez pomiaru cech psychologicznych.
4. **Przyszłe odpowiedzi.** W głównym teście profil pozostawał stały. Spośród 98 ocen użyliśmy 30 do personalizacji i 68 do sprawdzenia prognoz. Z 29 decyzji 19 nastąpiło po piątej ocenie autora. Pominęliśmy 10 wcześniejszych. Żadna decyzja nie służyła do uczenia. Samo uczestnictwo w zdarzeniu nie oznaczało aprobaty.

## Wynik główny

Błąd Briera to średnia kwadratów różnic między wynikiem a reakcją zakodowaną jako 0 lub 1. **Mniej znaczy lepiej.** Najpierw liczyliśmy średnią dla każdej osoby, następnie średnią osób. Każdy autor ma taką samą wagę.

| Metoda | 68 ocen | 19 decyzji |
| --- | ---: | ---: |
| Odsetek pozytywnych ocen u pozostałych osób | **0,2331** | 0,3099 |
| Średnia tego odsetka i odsetka z pięciu ocen osoby | 0,2466 | **0,3072** |
| Wspólne pole | 0,2342 | 0,3162 |
| Wspólne pole ze stałą poprawką osobistą | 0,2478 | 0,3153 |
| Pole dostrojone do pięciu sytuacji | 0,2452 | 0,3155 |
| Po przemieszaniu pięciu odpowiedzi | 0,2457 | 0,3158 |

Prosty odsetek pozytywnych ocen pozostałych autorów wystarczył, żeby uzyskać nieco mniejszy błąd niż wspólne pole. W pierwszych pięciu ocenach każdej osoby łącznie było 23 plusów na 30, później 43 na 68. Wszyscy mieli na początku przewagę plusów. Każda z pięciu podstawowych metod trafiła **43 z 68 ocen** oraz **9 z 19 decyzji**, zawsze wskazując odpowiedź pozytywną.

Sprawdziliśmy, czy ważne było przypisanie ocen do konkretnych sytuacji. U każdego autora policzyliśmy średni błąd po wszystkich różnych ułożeniach pięciu znaków, wliczając oryginalne. Dla Burney było tylko jedno ułożenie. Zysk prawdziwego przypisania wobec takiej kontroli wyniósł zaledwie 0,00055 dla ocen. Próbka nie daje mocnych podstaw, by uznać, że wykryliśmy trwałe upodobania.

| Autor | Wspólne pole | Po 5 ocenach | Wpływ na błąd ocen |
| --- | ---: | ---: | --- |
| Austen | 0,2372 | 0,2624 | Wzrost |
| Burney | 0,2591 | 0,2975 | Wzrost |
| Evelyn | 0,2359 | 0,2152 | Spadek |
| Pepys | 0,2635 | 0,2813 | Wzrost |
| Scott | 0,1902 | 0,1944 | Wzrost |
| Wordsworth | 0,2197 | 0,2202 | Wzrost |

U **Johna Evelyna** wystąpił obiecujący wyjątek. Dla trzech późniejszych ocen negatywnych model obniżył wynik za każdym razem, w tym dla powietrza na podmokłym terenie z 0,682 do 0,584. Obniżył też wynik kilku pozytywnych ocen, w tym widoku ogrodowej bramy z 0,662 do 0,585. Żaden wynik nie spadł poniżej progu. [Dziennik Evelyna, 21 października i 28 listopada 1644 roku](https://www.gutenberg.org/files/41218/41218-h/41218-h.htm).

Decyzje są próbą dodatkową. Pojedyncza odmowa Wordsworth ma w średniej autorów taką samą wagę jak osiem decyzji Scotta. Gdy nadać równą wagę każdej decyzji, błąd **rośnie** z 0,2781 do 0,2819 po dostrojeniu. Kierunek wniosku zależy od sposobu liczenia.

## Co sprawdziliśmy po zobaczeniu wyniku

Te trzy dodatkowe sprawdziany nie zmieniły modelu w teście głównym.

**Czy problemem jest próg?** U każdej osoby porównaliśmy wszystkie pary złożone z oceny pozytywnej i negatywnej. Wyższy wynik pozytywnej to punkt, remis to pół punktu. Średnia po osobach (AUC) wyniosła 0,502 dla wspólnego pola i 0,505 po dostrojeniu. Losowa kolejność daje w oczekiwaniu 0,5. Dla decyzji wynik spadł z 0,750 do 0,611 po dostrojeniu. Oba rodzaje decyzji miały tylko trzy osoby, a 22 porównania wielokrotnie wykorzystują te same wpisy.

**Czy bliżsi sąsiedzi pomogą?** Walidacja w każdej próbie wybrała najszersze pole. Po wymuszeniu węższego sąsiedztwa dostrojone pole w końcu rozpoznało kilka negatywnych ocen, lecz popełniło więcej innych błędów.

| Temperatura | Trafione plusy | Trafione minusy | Błąd ocen |
| --- | ---: | ---: | ---: |
| 0,250 | 43/43 | 0/25 | 0,2452 |
| 0,100 | 40/43 | 0/25 | 0,2551 |
| 0,035 | 36/43 | 4/25 | 0,3335 |

**Co dało uczenie w czasie gry?** Uruchomiliśmy na osobnej kopii wspólnego pola funkcje silnika `experiences` i `advance`. Po pierwszych pięciu ocenach silnik najpierw przewidywał reakcję, a potem poznawał zapisaną ocenę. Każda ocena oznaczała jeden krok uczenia. Użyliśmy tempa 0,5 i okresu półtrwania 30 aktualizacji. Dni między wpisami nie wpływały na zanik pamięci. Decyzje pomijaliśmy przy aktualizacji.

W porównaniu ze wspólnym polem prognozy ocen przesunęły się średnio o 0,0045 w wartości bezwzględnej, maksymalnie o 0,0156. Błąd ocen wyniósł 0,2354. Nie zmieniła się żadna odpowiedź przy progu 0,5. W tej konfiguracji wpływ każdego zdarzenia rozkłada się na wiele podobnych punktów. Symulacja sprawdza aktualizację pola, bez pełnego stanu emocjonalnego, zobowiązań czy relacji NPC.

## Wniosek dla Equilibrium

Na tym materiale nie wdrażałbym wyuczonego profilu jako domyślnej osobowości. Dzienniki pomagają znaleźć sytuacje, w których dobry model powinien zmienić zdanie. Sześć osób, różne epoki i tematy, selektywne wspomnienia i jedna interpretacja każdego fragmentu nie dają reprezentatywnego przekroju ludzi. Autor parafrazy znał reakcję, co mogło wpłynąć na dobór słów. Nie sprawdziliśmy też, czy historyczne teksty były obecne w treningu samego enkodera.

Następny test zacząłbym od **powtarzających się sytuacji z różnymi konsekwencjami**. Przykładowo ta sama osoba rozważa wizytę u przyjaciela, powrót do grupy po upokorzeniu i spotkanie z nowymi ludźmi po pojednaniu. Dla każdej sceny warto zapisać osobno to, co NPC wie przed decyzją, jego chwilowy stan, wybór i późniejszy skutek. Potem na nowych osobach sprawdzić, czy podmiana jednej wcześniejszej reakcji zmienia przede wszystkim podobne decyzje. To pozwoli odróżnić osobiste skojarzenie od ogólnej skłonności do mówienia „tak”.

## Odtworzenie eksperymentu

Z katalogu repozytorium z Pythonem 3.11+ i PyYAML uruchom `python -m eval.diary_pilot`. Gotowy indeks pozwala zrobić to offline. Testy z zainstalowanym pytest uruchomisz przez `python -m pytest -q --runslow tests/test_diary_pilot.py`.

[Protokół i dane](../data/diaries/README.md) · [Model](../experiment/diary_model.py) · [Procedura oceny](../eval/diary_pilot.py) · [Prognozy dla każdego wpisu](../eval/diary_results.json)
