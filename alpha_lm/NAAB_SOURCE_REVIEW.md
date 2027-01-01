# بررسی منبع آموزشی فارسی: Naab

**وضعیت: تأیید برای بررسی و آماده‌سازی مشروط؛ ورود به آموزش مسدود تا رفع موانع حقوقی و داده‌ای.**

## منبع شناسایی‌شده

- شناسه: `SLPL/naab`
- میزبان: https://huggingface.co/datasets/SLPL/naab
- پژوهش: Sabouri et al., *naab: A ready-to-use plug-and-play corpus for Farsi* (2022), https://arxiv.org/abs/2208.13486
- اندازهٔ اعلام‌شده در کارت داده: حدود 130 GB؛ فهرست فایل‌ها در میزبان در زمان بررسی حدود 137 GB.
- ساختار اعلام‌شده: 126 فایل train و 3 فایل test؛ در کارت داده split مستقل validation وجود ندارد.
- فرادادهٔ میزبان برچسب `mit` دارد، اما بخش «Licensing Information» در خود کارت داده عبارت مبهم `mit?` را درج کرده است.

## موانع و کنترل‌های اجباری

1. **مجوز:** برچسب MIT میزبان برای اثبات مجوز تمام اجزای تجمیع‌شده کافی نیست. تا زمان تأیید کتبی/مستند صاحبان داده یا ارائهٔ مجوز روشن برای هر جزء، کل Naab نباید به‌عنوان دادهٔ مجاز آموزش پذیرفته شود.
2. **منابع ترکیبی:** کارت داده از Common Crawl، MirasText، W2C، Wikipedia، Leipzig، VOA، پیکرهٔ شعر فارسی، TEP، AGP، OSCAR-fa، داده‌های Telegram و LSCP نام می‌برد. مجوز و محدودیت هر جزء باید جداگانه بررسی شود.
3. **حریم خصوصی:** سازندگان هشدار می‌دهند ممکن است اطلاعات شخصی در مجموعه باقی مانده باشد و مسئولیت آن را نمی‌پذیرند. داده‌های Telegram، شبکه‌های اجتماعی، AGP و هر بخش دارای اطلاعات شخصی/حساس تا انجام پالایش و بررسی حقوقی باید قرنطینه و از آموزش حذف شوند.
4. **تقسیم داده:** چون مجموعه فقط train/test دارد، نباید با تقسیم تصادفی خطوط یا پاراگراف‌های یک منبع، validation ساخت. validation باید از منابع مجاز و مستقل ساخته شود؛ test اصلی نیز فقط برای ارزیابی نهایی نگهداری شود.
5. **ممیزی:** پیش از آموزش باید برای هر فایلِ پذیرفته‌شده، URL دقیق، نسخه/commit منبع، مجوز و مدرک آن، attribution، اندازه و SHA-256 ثبت شود. فایل‌های ردشده و دلیل رد نیز در گزارش ممیزی، بدون نگهداری متن حساس، ثبت شوند.
6. **حفاظت از test:** فایل‌های test میزبان نباید در train یا validation ادغام شوند. برای سنجش مستقل، test اصلی یا یک test پاک‌سازی‌شده و مجازِ جداگانه حفظ شود.

## سیاست ذخیره‌سازی ALPHA در GitHub

- سورس، manifest، provenance، هش‌ها، اسکریپت‌های پاک‌سازی و گزارش ممیزی در مخزن GitHub نگهداری شوند.
- هیچ دادهٔ خامِ 137 GB یا دادهٔ شخصی در Git معمولی یا مخزن عمومی قرار نگیرد.
- Git LFS فایل واقعی را خارج از Git نگه می‌دارد و فقط pointer را در مخزن ثبت می‌کند. سقف اندازهٔ هر فایل در Git LFS برای Free/Pro برابر 2 GB است؛ سهمیهٔ رایگان Free/Pro برابر 10 GiB ذخیره‌سازی و 10 GiB پهنای باند است. بنابراین کل Naab در حساب Free/Pro بدون هزینهٔ اضافه قابل نگهداری نیست. خردکردن فایل‌ها این محدودیت تجمعی را رفع نمی‌کند.
- تا زمانی که ظرفیت و هزینهٔ ذخیره‌سازی تأیید نشده، فایل‌های داده در GitHub بارگذاری نمی‌شوند و هیچ دانلودی روی گوشی/رایانهٔ مالک انجام نمی‌شود.
- مسیر عملی کم‌هزینه‌تر: نگهداری manifest و گزارش ممیزی در GitHub و اجرای مرحله‌ای pipeline روی runner ابری موقت، فقط پس از اثبات مجوز و تأمین فضای کاری کافی؛ دادهٔ خام نباید در artifact عمومی منتشر شود.

## تصمیم اجرایی

تأیید مالک برای بررسی Naab ثبت شد. این تأیید به معنی اثبات حقوق نشر اجزای داده یا اجازهٔ انتشار خود مجموعه نیست. در وضعیت فعلی، Naab **منبع نامزد** است، نه corpus آمادهٔ آموزش. تا بسته‌شدن موانع بالا، نباید آن را در manifest آموزشی با مجوز قطعی ثبت کرد، به train انتقال داد یا مدل ALPHA را با آن آموزش داد.

## منابع بررسی

- Dataset card: https://huggingface.co/datasets/SLPL/naab
- Dataset files: https://huggingface.co/datasets/SLPL/naab/tree/main/data
- Paper: https://arxiv.org/abs/2208.13486
- Git LFS limits: https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage
- Git LFS billing and quotas: https://docs.github.com/en/billing/concepts/product-billing/git-lfs


## اصلاحیهٔ ممیزی فراداده (۳۰ دسامبر ۲۰۲۶)

بازبینی دوبارهٔ کارت داده و `dataset_info.json` دوگانگی مهمی را نشان می‌دهد:

- کارت داده و فرادادهٔ Hugging Face فیلد `license: mit` دارند.
- همان `dataset_info.json` در بخش citation مقدار `copyright = Creative Commons Attribution Non Commercial Share Alike 4.0 International` را برای مقاله/ارجاع ثبت می‌کند. این مقدار لزوماً مجوز خود corpus نیست، اما ابهام فراداده را بیشتر می‌کند.
- متن کارت داده در بخش مجوز صریحاً `mit?` نوشته است، نه یک اعلامیهٔ قطعی و بی‌ابهام.
- کارت داده می‌گوید مجموعه از چند corpus مستقل، Common Crawl، مجموعه‌های اجتماعی و دادهٔ ارائه‌شده توسط شخص ثالث ساخته شده است و مسئولیت اطلاعات شخصی احتمالی را نمی‌پذیرد.

**تصمیم سخت‌گیرانه:** فعلاً هیچ‌یک از ۱۳۷ GB به‌صورت یک‌جا مجاز فرض نمی‌شود. مجوز هر منبع جزء باید از upstream آن منبع و در صورت لزوم از گردآورندگان Naab تأیید شود. تا آن زمان، Naab فقط برای طراحی فرایند ممیزی و آزمایش فنی با دادهٔ مصنوعی/مجاز استفاده می‌شود، نه برای pretraining مدل.

## اصلاح مسیر split و جلوگیری از نشت داده

کارت داده می‌گوید train/test با تقسیم تصادفی corpus ساخته شده‌اند. بنابراین جداسازی موجود الزاماً منبع‌محور نیست و ممکن است محتوای نزدیک یا تکراری میان train و test وجود داشته باشد. فایل‌های test میزبان نباید در آموزش استفاده شوند. برای ارزیابی معتبر ALPHA باید یک مجموعهٔ آزمون جدید، پاک‌سازی‌شده، دارای مجوز روشن و از نظر منبع و محتوای تکراری مستقل ساخته شود. validation نیز باید از داده‌های مجازِ جدا از train و test تهیه شود.

## مراجع دقیق اصلاحیه

- Dataset card: https://huggingface.co/datasets/SLPL/naab
- Dataset metadata: https://huggingface.co/datasets/SLPL/naab/blob/main/dataset_info.json
- Dataset files: https://huggingface.co/datasets/SLPL/naab/tree/main/data
- Paper: https://arxiv.org/abs/2208.13486
- Git LFS per-file limits: https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage
- Git LFS quotas: https://docs.github.com/en/billing/concepts/product-billing/git-lfs
