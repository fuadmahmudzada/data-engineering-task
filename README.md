Qeyd: README-də daha çox task-ı necə həll etdiyimi izah etməyə çalışmışam. Tapşırıq Azərbaycan dilində olduğu üçün bunu da azərbaycanca yazdım.

# Kitab mağazası satış datası

Burada üç CSV faylını təmizləyib PostgreSQL-ə yükləyən Python skripti (`load_data.py`), 5 analitik SQL query-si və load-dan sonra işləyən data quality check-lər (`sql/checks.sql`) yer alır. Bu, data engineering mentorship proqramına qəbul üçün hazırladığım test tapşırığıdır.

## Necə işə salmaq olar?

Lazım olan alətlər: Git, Docker Desktop (Docker engine-in aktiv olduğundan əmin olun yəni docker i açın yoxsa işləməyəcək mənim kimi açmasaz) və Python. Mən Python 3.11.1 istifadə etmişəm, command-ları isə Windows PowerShell-də yoxlamışam.

```
git clone <repo-url>
cd <repo-qovluğu>
docker compose up -d db
docker compose ps
```

`docker compose ps` yazanda `db` container-i `healthy` statusuna keçənə qədər 10-15 saniyə gözləyirik. Sonra:

```
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python load_data.py
```

Skript əvvəlcə `sql/schema.sql` faylını işə salır (`CREATE TABLE IF NOT EXISTS`), yəni table-ları əllə yaratmağa ehtiyac yoxdur. Query-ləri isə belə run edirəm:

```
Get-Content sql\q1_monthly_revenue.sql | docker compose exec -T db psql -U postgres -d bookstore
```

5432 portu kompüterdə başqa bir PostgreSQL servisi tərəfindən tutulmuş ola bilər. Məndə belə oldu və skript "password authentication failed" error-u verdi. Belə olanda root qovluqda `.env` faylı yaradıb içinə `DB_PORT=5433` yazıram və `docker compose up -d db` command-ını yenidən işlədirəm. Skripti run etməzdən əvvəl isə terminalda `$env:DB_PORT="5433"` təyin edirəm. Skript connection ayarlarını `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD` və `DB_NAME` environment variable-larından oxuyur.

Database-i sıfırdan qaldırmaq üçün `docker compose down -v` istifadə edirəm.

Skripti ardıcıl iki dəfə run etdim. Təzə database-də ilk run-ın output-u belə oldu:

```
customers: read 326, dropped 6, loaded 320
  dropped 6: duplicate customer_id
  customer_id unique: yes
products: read 60, dropped 0, loaded 60
  product_id unique: yes
orders: read 2425, dropped 112, loaded 2313
  dropped 44: blank customer_id
  dropped 25: unknown product
  dropped 25: duplicate order_id
  dropped 18: quantity <= 0
  order_id unique: yes
  new 2313, status changed 0, unchanged 0
checks after load
  dim_customer: 320 rows in db, same as loaded, ok
  dim_product: 60 rows in db, same as loaded, ok
  fact_orders: 2313 rows in db, same as loaded, ok
  revenue: total 44372.80, sum of months 44372.80, ok
data quality checks
  quantity <= 0: 0, ok
  amount differs from quantity * unit_price: 0, ok
  status not completed, cancelled or refunded: 0, ok
  order without a known customer: 0, ok
  order without a known product: 0, ok
  order before the customer signup date: 0, ok
```

İkinci run-da da eyni sətirlər çıxdı (sadəcə `new 0, status changed 0, unchanged 2313` oldu). İki run-dan sonra table-lardakı row sayını birbaşa database-dən yoxladım:

```
  c  | p  |  o   
-----+----+------
 320 | 60 | 2313
(1 row)
```

Hər şeyi tək command-la Docker daxilində run etmək də mümkündür (bonus hissə):

```
docker compose up --build -d
docker compose logs pipeline
docker compose ps -a
```

`pipeline` servisi `db` container-i `healthy` olana qədər gözləyir, skripti bir dəfə run edib dayanır. `docker compose ps -a` output-unda `pipeline` servisi `Exited (0)`, `db` isə `healthy` göründü, log-larda da yuxarıdakı eyni sətirlər çıxdı. Container database-ə daxili şəbəkə ilə `db:5432` üzərindən qoşulur, ona görə `.env`-dəki `DB_PORT` ona təsir etmir. `data/` qovluğu read-only rejimdə mount olunur, drop edilən sətirlər isə `rejected/` qovluğuna yazılır və lokal kompüterdə görünür. `docker compose run --rm pipeline` ilə yenidən yoxlayanda database-dəki saylar yenə 320, 60 və 2313 qaldı.

## Data problemləri və qərarlarım

Skript hər fayl üçün oxunan, drop edilən (səbəbi ilə birlikdə) və load olunan row sayını göstərir. Drop edilən sətirlər ayrıca `reason` sütunu ilə `rejected/` qovluğuna CSV kimi yazılır. Bu qovluq git-də yoxdur və hər run zamanı yenidən yaradılır. Bir sətirdə bir neçə problem varsa, yalnız ilk tapılan səbəb qeyd olunur.

`customers.csv`: 326 row oxunub, 6-sı drop edilib, 320-si load olunub. 6 müştərinin ID-si iki dəfə təkrarlanır (məsələn, C0038, C0100, C0285). Hər iki sətirdə məlumatlar eynidir, sadəcə birində ad tam böyük hərflə yazılıb ("ELNUR HƏSƏNLI" və "Elnur Həsənli"). Duplicate dedikdə eyni `customer_id`-ni nəzərdə tuturam və adı tam böyük hərflə yazılan sətri drop edirəm. İlk qarşıma çıxan sətri saxlamaq təsadüfi seçim olardı, çünki böyük hərfli sətir bəzən birinci, bəzən ikinci gəlir.

`customers.csv`, şəhər: eyni şəhər fərqli formalarda yazılıb: " Bakı" (əvvəlində boşluq), "baku " (sonunda boşluq), "BAKU", "Baki", "SUMGAIT", "GANJA", "Sheki", "Lenkeran". Hamısını 5 standart ada uyğunlaşdırdım: Bakı, Sumqayıt, Gəncə, Şəki, Lənkəran. Bunu əvvəlcədən təyin olunmuş sabit mapping dictionary ilə edirəm. Dictionary-də olmayan yeni yazılış gəlsə, skript error verib dayanır, özündən təxmini uyğunlaşdırma aparmır.

`customers.csv`, tarix: `signup_date` üç formatda gəlir: `2024-07-04`, `19.06.2025` və `14/03/2025`. Nöqtə və `/` ilə yazılanlarda gün əvvəldə gəlir (bəzi tarixlərdə ilk rəqəm 12-dən böyükdür). Hamısını standart `DATE` tipinə çevirdim.

`customers.csv`, email: bəzi müştərilərin email-i boşdur (məsələn, C0110). Onları `NULL` olaraq saxladım, yerinə saxta data yazmadım. Onsuz da heç bir query email sütunundan istifadə etmir. Dolu olanlar isə düzgün formatdadır, onlara dəymədim.

`products.csv`: 60 row oxunub, heç biri drop edilməyib. Kateqoriyalar qarışıq yazılıb: "biznes " (sonunda boşluq), "TARIX", "usaq kitablari", "BƏDİİ" (bədii ədəbiyyatın qısaldılmış forması). Mapping ilə hamısını 5 kateqoriyaya saldım: Biznes, Tarix, Uşaq kitabları, Texnologiya, Bədii ədəbiyyat. Burada ən mübahisəli qərar "IT" ilə bağlı oldu. Digər kateqoriyaların 2-3 fərqli yazılışı olduğu halda "IT" həmişə eyni cür yazılıb. Buna görə onu Texnologiya kateqoriyasının qısa adı kimi götürdüm. Əmin deyiləm, bəlkə də ayrıca kateqoriya kimi nəzərdə tutulub — bu qərar Q5-in nəticəsinə təsir edə bilər.

`products.csv`, qiymət: qiymətlər string kimi gəlir və üç formada yazılıb: `6.00`, `25,00` (vergüllü) və `22 AZN`. " AZN" hissəsini silirəm, vergülü nöqtəyə çevirirəm və `NUMERIC(10,2)` kimi saxlayıram. İki kitabın (P001, P045) qiyməti boşdur, onları `NULL` saxladım. Sifariş sətirlərinin öz qiyməti olduğu üçün bu, revenue hesablamasına təsir etmir.

`orders_2026_08_10.csv`: 2425 row oxunub, 112-si drop edilib, 2313-ü load olunub.

25 row duplicate `order_id`-dir (məsələn, O000048). Bütün sütunlar eyni olduğu üçün birini saxlayıb digərini drop edirəm.

18 row-da `quantity` mənfidir (məsələn, O001295-də `quantity` -1-dir). Bunları drop etdim. Mənfi rəqəmin texniki səhv, yoxsa qaytarma olduğunu dəqiq bilmək olmur; qaytarılan sifarişlər onsuz da `status` sütununda (`refunded`) göstərilir.

25 row `products` table-ında olmayan P999 məhsuluna aiddir (məsələn, O001592). Foreign key real məhsul tələb etdiyi üçün bunları drop etdim.

44 row-da `customer_id` boşdur (məsələn, O001407). Bunları da drop etdim. Bu, bir qədər çətin qərar idi: onları müştərisiz "guest order" kimi saxlamaq da olardı, amma onda Q3-dəki şəhərlər üzrə revenue cəmi Q1-dəki ümumi revenue ilə üst-üstə düşməzdi. Drop edilən sətirlər `rejected/orders.csv` faylına yazıldığı üçün heç bir data itmir.

`orders_2026_08_10.csv`, vaxt və status: `order_ts` üç formatda gəlir: `2026-10-28T03:29:40`, `2026-10-05 15:13:51` və `05.10.2026 22:15` (saniyəsiz). Hər format üçün ayrıca qayda yazıb hamısını `TIMESTAMP`-a çevirdim. Status dəyərləri "completed", "Completed" və "COMPLETED" kimi qarışıq yazılıb, hamısını lowercase etdim. Statuslar `completed`, `cancelled` və `refunded`-dir; `refunded` statusunu PDF-dəki "geri qaytarılmış" kimi qəbul edirəm.

Qalan sətirlərdəki `unit_price` `products` table-ındakı qiymətlərlə eynidir (yoxlamışam), amma iki məhsulun qiyməti boş olduğuna görə revenue-nu birbaşa sifariş sətrindəki qiymətdən hesablayıram.

`orders_2026_11_01.csv` faylı bonus tapşırıq üçündür, əsas (core) load zamanı ona toxunmamışam.

## Model

Database-də üç table var: fact table olan `fact_orders` və iki dimension table — `dim_customer` və `dim_product`.

`dim_customer`: `customer_id` (primary key), `full_name`, `city`, `signup_date`, `email`. `dim_product`: `product_id` (primary key), `title`, `category`, `price`. `fact_orders`: `order_id` (primary key), `order_ts`, `customer_id`, `product_id`, `quantity`, `unit_price`, `amount`, `status`. `fact_orders`-dan hər iki dimension table-a foreign key var.

Fact table-ın granularity-si bir sifariş — bir sətir prinsipinə əsaslanır: cleaning-dən sonra `order_id` təkrarlanmır. `amount` sütunu load zamanı `quantity * unit_price` kimi hesablanır ki, bütün query-lər eyni rəqəmi cəmləsin. Primary key kimi mənbə fayllardakı ID-ləri götürmüşəm. Surrogate key datanın tarixçəsini saxlamaq üçün lazım olur, bu tapşırıqda isə tarixçə saxlamırıq. Ayrıca date dimension table yaratmadım: Q1 query-si ayı birbaşa `order_ts` sütunundan çıxarır və əlavə date table-ın olması bu 5 query-nin heç birinə praktiki üstünlük verməzdi.

Skriptin təkrar run edilməsi `INSERT ... ON CONFLICT (key) DO UPDATE` (`upsert`) ilə həll olunub. Primary key database-də varsa sətir yenilənir, yoxdursa yeni sətir kimi əlavə olunur.

## SQL sualları

Revenue qərarım: gəlir yalnız `status`-u `completed` olan sifarişlərdən hesablanır. Ləğv olunmuş (`cancelled`) və geri qaytarılmış (`refunded`) sifarişlər bura daxil deyil, çünki `cancelled` sifarişin ödənişi ümumiyyətlə olmayıb, `refunded` sifarişin pulu isə geri qaytarılıb. Revenue sifariş sətrindəki `quantity * unit_price` hasilidir, discount sütunu yoxdur. Hər sifarişin yalnız bir status-u var, ona görə `refunded` sifarişləri `completed`-dən ayrıca çıxmıram — onlar onsuz da filtrdən keçmir. Beş query-nin hamısında eyni `status = 'completed'` filtri istifadə olunub. Sifariş və müştəri sayı da yalnız bu sifarişlərə əsasən hesablanır.

Q1, `sql/q1_monthly_revenue.sql`: hər ay üzrə revenue və sifariş sayı.

```
  month  | revenue  | orders 
---------+----------+--------
 2026-08 | 15136.80 |    637
 2026-09 | 14396.40 |    595
 2026-10 | 14839.60 |    658
(3 rows)
```

Ay dəyəri `TO_CHAR(order_ts, 'YYYY-MM')` ilə çıxarılır. Üç ayın cəmi 44372.80 edir; skriptin sonundakı yoxlama bunu fact table-dakı ümumi revenue ilə müqayisə edir.

Q2, `sql/q2_top5_books.sql`: revenue-ya görə ən çox satılan 5 kitab.

```
 product_id |  title   |  category   | revenue 
------------+----------+-------------+---------
 P038       | Kitab 38 | Tarix       | 2100.00
 P022       | Kitab 22 | Texnologiya | 1680.00
 P007       | Kitab 7  | Biznes      | 1505.00
 P006       | Kitab 6  | Biznes      | 1345.50
 P053       | Kitab 53 | Tarix       | 1315.60
(5 rows)
```

`ORDER BY revenue DESC, product_id LIMIT 5` istifadə etmişəm. Bərabərlik olarsa `product_id`-yə görə sıralanır ki, nəticə hər run-da deterministik çıxsın.

Q3, `sql/q3_city_revenue_customers.sql`: hər şəhər üzrə revenue və müştəri sayı.

```
   city   | revenue  | customers 
----------+----------+-----------
 Bakı     | 25098.40 |       181
 Gəncə    |  7404.40 |        55
 Sumqayıt |  6885.00 |        51
 Şəki     |  3358.20 |        21
 Lənkəran |  1626.80 |        11
(5 rows)
```

Müştəri sayı dedikdə ən azı bir `completed` sifarişi olan müştəriləri götürmüşəm (revenue ilə eyni baza üzərindən). Şəhərdə qeydiyyatda olan bütün müştəriləri də saymaq olardı, amma bu yanaşmada query sadə `JOIN` və `GROUP BY` ilə həll olunur. Beş şəhərin cəmi 319 edir və Q4-dəki müştəri sayı ilə üst-üstə düşür.

Q4, `sql/q4_repeat_customers_pct.sql`: müştərilərin neçə faizi 1-dən çox sifariş verib.

```
 customers | repeat_customers | repeat_percent 
-----------+------------------+----------------
       319 |              315 |          98.75
(1 row)
```

Məxrəcdə ən azı bir `completed` sifarişi olan 319 müştərini götürmüşəm (database-də 320 müştəri var, amma birinin heç `completed` sifarişi yoxdur). Sayılan sifarişlər də yalnız `completed` olanlardır. Bütün 320 müştəriyə bölsəydim, faiz bir qədər fərqli çıxardı. Hər iki yanaşma məntiqlidir, amma mən real alıcılar arasındakı təkrar alış (repeat purchase) faizini ölçməyi üstün tutdum.

Q5, `sql/q5_top_book_per_category.sql`: hər kateqoriyada revenue-ya görə 1-ci yerdə olan kitab.

```
    category     | product_id |  title   | revenue 
-----------------+------------+----------+---------
 Bədii ədəbiyyat | P029       | Kitab 29 | 1210.00
 Biznes          | P007       | Kitab 7  | 1505.00
 Tarix           | P038       | Kitab 38 | 2100.00
 Texnologiya     | P022       | Kitab 22 | 1680.00
 Uşaq kitabları  | P003       | Kitab 3  | 1144.00
(5 rows)
```

`RANK() OVER (PARTITION BY category ORDER BY revenue DESC)` istifadə edib rank-i 1 olanları seçmişəm. Bərabərlik olsaydı hər iki kitab görünərdi, `ROW_NUMBER` isə birini təsadüfi gizlədərdi. Bu datada hər kateqoriyadan bir sətir çıxdı, yəni bərabərlik yoxdur.

## Daha çox vaxtım olsaydı

`upsert` məntiqi köhnə sətirləri silmir. Mənbə faylından çıxarılan və ya cleaning qaydası dəyişdiyi üçün artıq yüklənməməli olan sətirlər database-də qalar. Skript sonda row sayını yoxlayıb `MISMATCH` yazır, amma özü avtomatik düzəliş etmir.

Drop edilən sətirlər hələlik yalnız `rejected/` qovluğunda CSV faylları kimi saxlanılır. Onları database-də ayrıca table-a yazsaydım, SQL ilə analiz etmək daha rahat olardı.

Şəhər və kateqoriya mapping-ləri kodda hardcoded yazılıb. Yeni yazılış gələndə skript error verib dayanır və dictionary-ni əllə yeniləmək lazım olur. IT kateqoriyası ilə bağlı verdiyim qərarı da biznes tərəflə dəqiqləşdirmək lazımdır.

`status = 'completed'` filtri 5 query faylının hamısında təkrarlanır. Biznes qaydası dəyişsə, 5 faylın hamısına əl gəzdirmək lazım olacaq. Bunun üçün database-də `view` yaratmamışam.

## Incremental load (bonus)

`orders_2026_11_01.csv` faylında 68 row var: 60 yeni və 8 mövcud sifariş. Mövcud 8 sifarişdə yalnız `status` dəyişib (`completed` əvəzinə `refunded` olub); tarix, müştəri, məhsul, miqdar və qiymət eyni qalıb. Yeni sətirlərin birində `customer_id` boş olduğu üçün əvvəlki qaydalarla drop edilir.

Faylı mövcud datanın üzərinə yükləmək üçün skripti belə run edirəm:

```
python load_data.py orders_2026_11_01.csv
```

Fayl adı ötürülməyəndə skript əvvəlki kimi yalnız `orders_2026_08_10.csv` faylını yükləyir. Yükləmə eyni `upsert` məntiqi ilə işləyir: `order_id` database-də varsa sətir (`status` da daxil olmaqla) yenilənir, yoxdursa yeni sətir kimi əlavə olunur. Yeni sətirlər əvvəlki cleaning qaydalarından keçir, drop edilən sətir isə `rejected/orders_2026_11_01.csv` faylına yazılır. Skript database-ə yazmazdan əvvəl mövcud sifarişlərlə müqayisə aparıb neçə sətrin yeni olduğunu, neçəsinin isə status-unun dəyişdiyini çıxarır. Core fayl (`orders_2026_08_10.csv`) artıq database-də olduğu halda bu fayl yüklənəndən sonrakı output:

```
customers: read 326, dropped 6, loaded 320
  dropped 6: duplicate customer_id
  customer_id unique: yes
products: read 60, dropped 0, loaded 60
  product_id unique: yes
orders_2026_11_01: read 68, dropped 1, loaded 67
  dropped 1: blank customer_id
  order_id unique: yes
  new 59, status changed 8, unchanged 0
checks after load
  dim_customer: 320 rows in db, same as loaded, ok
  dim_product: 60 rows in db, same as loaded, ok
  fact_orders: 2372 rows in db, same as before + new, ok
  revenue: total 45171.40, sum of months 45171.40, ok
data quality checks
  quantity <= 0: 0, ok
  amount differs from quantity * unit_price: 0, ok
  status not completed, cancelled or refunded: 0, ok
  order without a known customer: 0, ok
  order without a known product: 0, ok
  order before the customer signup date: 0, ok
```

Eyni faylı ikinci dəfə yükləyəndə `new 0, status changed 0, unchanged 67` çıxdı və database-də yenə 320, 60 və 2372 row qaldı. Yükləmədən sonra Q1 query-sinin nəticəsi:

```
  month  | revenue  | orders 
---------+----------+--------
 2026-08 | 15099.80 |    635
 2026-09 | 14347.90 |    592
 2026-10 | 14788.60 |    655
 2026-11 |   935.10 |     49
(4 rows)
```

8 sifarişin status-u `completed`-dən `refunded`-ə dəyişdiyi üçün əvvəlki üç ayın revenue göstəricisi və sifariş sayı azaldı (məsələn, avqustda 637-dən 635-ə düşdü), noyabr ayı isə cədvələ əlavə olundu. "SQL sualları" bölməsindəki nəticələr yalnız `orders_2026_08_10.csv` faylı yüklənəndən sonrakı ilkin vəziyyəti göstərir.

## Data quality checks (bonus)

Hər load-un sonunda `load_data.py` database-dəki datanı `sql/checks.sql` faylındakı 6 post-load check ilə yoxlayır:

1. `quantity <= 0` — miqdarı 0 və ya mənfi olan sifarişlər.
2. `amount differs from quantity * unit_price` — `amount` sütununun `quantity * unit_price` hasilindən fərqlənməsi.
3. `status not completed, cancelled or refunded` — icazə verilən 3 status-dan kənar dəyərlər.
4. `order without a known customer` — `dim_customer` table-ında qarşılığı olmayan sifarişlər.
5. `order without a known product` — `dim_product` table-ında qarşılığı olmayan sifarişlər.
6. `order before the customer signup date` — sifariş tarixinin müştərinin `signup_date` tarixindən əvvələ düşməsi.

Hər check qaydanı pozan sətirlərin sayını (`bad_rows`) qaytarır. Hər hansı check-də `bad_rows > 0` olarsa (və ya row/revenue yoxlamasında `MISMATCH` çıxarsa), skript `FAIL` yazır və non-zero exit code ilə dayanır. `sql/checks.sql` faylını əllə də run etmək mümkündür:

```
Get-Content sql\checks.sql | docker compose exec -T db psql -U postgres -d bookstore
```

Təmiz yükləmədən sonra manual check output-u:

```
                 check_name                  | bad_rows 
---------------------------------------------+----------
 quantity <= 0                               |        0
 amount differs from quantity * unit_price   |        0
 status not completed, cancelled or refunded |        0
 order without a known customer              |        0
 order without a known product               |        0
 order before the customer signup date       |        0
(6 rows)
```

Nə qədər vaxtım getdi

<img width="1571" height="672" alt="image" src="https://github.com/user-attachments/assets/b09e48f0-e717-4415-ae55-2e3a5564899d" />


Aİ-dan readme-ni səliqəyə salmaq , google əvəzi search etmək üçün  data engineering qərarı ilə bağlı bəzi şeylərdə kömək üçün istifadə etmişəm, pytgon library tamamilə əzbəri bilmədiyimdən orda da assist olub mənə syntaxda falan
