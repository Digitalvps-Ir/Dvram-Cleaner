# Dvram Cleaner

افزونهٔ مستقل LuCI برای OpenWrt 25.12. هر دو نسخه پاک‌سازی را فقط پس از تأیید کاربر اجرا می‌کنند.

| نسخه | کاربرد | مسیر در LuCI |
|---|---|---|
| **Lite** | نمایش RAM قابل‌استفاده، RAM کل، کش، Swap و OOM. پاک‌سازی دستی کش فایل، slab یا هردو. | **Services → Dvram Cleaner Lite** |
| **Full** | قابلیت‌های Lite و اطلاعات کامل، تنظیمات و کنترل‌های zram. | **Services → Dvram Cleaner** |
| **Dvram Resources** | خواندن درخواستی فضای فلش، `/tmp`، فریمور و شمارنده‌های I/O در صورت پشتیبانی کرنل. بستهٔ مستقل اختیاری و فقط‌خواندنی است. | **Services → Dvram Resources** |

در Vantage موبایل، **Services** را در نوار پایین باز کنید. ورودی هر نسخه پس از نصب بستهٔ همان نسخه برای نشست دارای دسترسی ظاهر می‌شود. آدرس‌های قدیمی زیر **Status** برای بوکمارک‌ها کار می‌کنند. زبان رابط Dvram انگلیسی است و جدا از زبان کلی LuCI تنظیم می‌شود.

## رفتار نصب و اجرا

بسته‌ها مستقل از `zram-swap` هستند. نام روتر، فایل‌های تنظیمات سیستم، DNS، شبکه و رفتار Swap هنگام نصب حفظ می‌شوند. بعد از نصب، بستهٔ APK ثبت RPC را بازخوانی می‌کند. صفحهٔ LuCI را تازه کنید تا منوی Services را ببینید.

افزونهٔ حافظه daemon، Cron و نظرسنجی دوره‌ای ندارد. پردازش ucode در زمان درخواست خواندن یا اجرای عمل آغاز می‌شود. دو نسخه برای جلوگیری از پاک‌سازی هم‌زمان از قفل و زمان مشترک در tmpfs استفاده می‌کنند. بعد از `sync` موفق، زمان شروع ثبت می‌شود و پاک‌سازی با فاصلهٔ ۱۵ ثانیه‌ای نسبت به آن بررسی می‌شود. درخواست در صورت خطای زمان‌سنج، همگام‌سازی دیسک یا نوشتن در هسته، خطای مربوط را برمی‌گرداند.

در صفحهٔ قابل‌مشاهده، بازکردن اولیه یا Refresh یک بار وضعیت را می‌خواند. تب پنهان و بازگشت به تب به‌تنهایی خواندن تازه ایجاد نمی‌کنند. در Full، **ابزارهای پیشرفته** آمار تکمیلی و کنترل‌های دستی را نشان می‌دهد. دکمهٔ **Load zram details** جزئیات zram را با درخواست کاربر می‌خواند. اگر بعد از تأیید یک عملیات صفحه پنهان یا بسته شود، همان درخواست می‌تواند کامل شود و خواندن تکمیلی تا درخواست صریح بعدی انجام نمی‌شود. [پرامپت اجرایی و معیارهای پذیرش](docs/PROMPT-MANAGED-IDLE.fa.md)

در Full، کنترل‌ها وقتی در دسترس‌اند که `zram-swap` رسمی روی همان روتر نصب باشد. عملیات شروع، توقف، فشرده‌سازی مجدد و تغییر تنظیمات مستقل‌اند. توقف هنگام وجود صفحات Swap یا نامعتبر بودن آمار Swap رد می‌شود. اندازه، الگوریتم موجود در هسته و اولویت، فقط با ذخیرهٔ صریح در System ثبت می‌شوند و برای راه‌اندازی بعدی‌اند. درخواست ذخیره هنگام وجود تغییرات معلق یا override فعال UCI رد می‌شود. ذخیرهٔ دوبارهٔ همان مقادیر روی فلش نمی‌نویسد. Lite وضعیت Swap و RAM را می‌خواند.

آزادسازی کش و بازسازی آن می‌تواند موقتاً فعالیت دیسک را زیاد کند. zram هنگام جابه‌جایی صفحات مصرف CPU دارد. برای اولین بررسی کمبود حافظه، MemAvailable و خطاهای OOM را بخوانید. [مستندات drop_caches](https://docs.kernel.org/admin-guide/sysctl/vm.html#drop-caches) · [مستندات zram](https://docs.kernel.org/admin-guide/blockdev/zram.html)

[دانلود APKهای امضاشدهٔ 1.4.10](https://github.com/Digitalvps-Ir/Dvram-Cleaner/releases/tag/v1.4.10) · [گالری تصاویر](docs/SCREENSHOTS.fa.md)

## نصب APK امضاشده

فایل‌های باندل انتشار را به پوشهٔ `/tmp/dvram-cleaner` منتقل کنید. نسخهٔ 1.4.10 با کلید جدید امضا شده است. فایل عمومی `dvram-cleaner-release.pem` همان باندل را همراه بسته بردارید. برای ارتقا از نسخهٔ فارسی، ابتدا بستهٔ ترجمهٔ قدیمی را طبق جدول README حذف کنید.

```sh
cd /tmp/dvram-cleaner
sha256sum -c SHA256SUMS || exit 1
work="$(mktemp -d /tmp/dvram-keys.XXXXXX)"
trap 'rm -rf "$work"' EXIT
cp /etc/apk/keys/* dvram-cleaner-release.pem "$work/"
apk --keys-dir "$work" add ./luci-app-dvram-cleaner-1.4.10-r1.apk
```

برای Lite، فایل `luci-app-dvram-cleaner-lite-1.4.10-r1.apk` را جایگزین کنید. هر نسخه جداگانه نصب می‌شود و نصب و حذف افزونه‌ها از وضعیت zram مستقل است.

کلیدهای رسمی و کلید عمومی انتشار در یک پوشهٔ موقت استفاده می‌شوند. تنظیمات اعتماد دائمی APK حفظ می‌شوند.

برای پنل مستقل منابع، بستهٔ `luci-app-dvram-resources-1.4.10-r1.apk` را با همان کلید عمومی نصب کنید. در **Services → Dvram Resources**، دکمهٔ **Read resources** وضعیت RAM، mountها و شمارندهٔ I/O را می‌خواند. **Read storage sizes** ظرفیت‌ها را جداگانه می‌خواند. صفر فضای قابل‌نوشتن در ردیف SquashFS `/rom` رفتار طبیعی فریمور فقط‌خواندنی است. ظرفیت `/tmp` سقف فایل‌سیستم موقت و مقدار مصرف‌شده سهم فعلی آن است.

## ساخت و تست

```sh
# اختیاری، همان کوچک‌ساز محیط ساخت انتشار
npm install --prefix /path/to/host-tools --no-audit --no-fund terser@5.51.4
export DVRAM_TERSER=/path/to/host-tools/node_modules/terser/bin/terser
# اختیاری، فشرده‌سازی CSS در میزبان ساخت
npm install --prefix /path/to/host-tools --no-audit --no-fund esbuild@0.27.3
export DVRAM_ESBUILD=/path/to/host-tools/node_modules/.bin/esbuild
# اختیاری، Deflate فشرده‌تر روی میزبان ساخت
export DVRAM_ZOPFLI=/path/to/zopfli

sh build.sh /path/to/official-openwrt-sdk /path/to/luci-source /path/to/signing-key.pem

python3 tests/live.py --edition lite --managed-ui --image /path/to/openwrt-x86-64-squashfs.img \
  --package dist/luci-app-dvram-cleaner-lite-1.4.10-r1.apk \
  --key dist/dvram-cleaner-release.pem --output /tmp/dvram-lite-result.json

python3 tests/compare.py --image /path/to/openwrt-x86-64-squashfs.img \
  --baseline dist/luci-app-dvram-cleaner-1.2.0-r1.apk \
  --candidate dist/luci-app-dvram-cleaner-1.3.0-r1.apk \
  --candidate-method status_summary \
  --key dist/dvram-cleaner-release.pem --cost-probe /path/to/status-cost

python3 tests/resources.py --image /path/to/openwrt-x86-64-squashfs.img \
  --package dist/luci-app-dvram-resources-1.4.2-r1.apk \
  --key dist/dvram-cleaner-release.pem --output /tmp/dvram-resources-result.json
```

ساخت روی WSL از ابزار بسته‌بندی SDK رسمی OpenWrt 25.12.6، ابزارهای LuCI و در صورت تعیین متغیر میزبان از Terser استفاده می‌کند. حالت بدون Terser از jsmin رسمی LuCI برای رابط استفاده می‌کند. تولید APK به user namespace محلی نیاز دارد. تست QEMU با یک دیسک QCOW جدا و شبکهٔ محدود به میزبان انجام می‌شود. اجرای تست کامل از `--zram-packages`، `--pageout`، `--cost-probe`، `--browser` و برای ARM64 از `--qemu` و `--arm-uefi` پشتیبانی می‌کند. [گزارش انتشار 1.4.2](docs/RELEASE-1.4.2.fa.md)

## رفرنس طراحی

- [RamFree](https://github.com/sbwml/luci-app-ramfree) ایدهٔ رابط کوچک را دارد. ترتیب اجرای دستورها و گزارش خطا در Dvram بازنویسی شده‌اند.
- [PeDitXOS Cleanup Memory](https://github.com/peditx/PeDitXOs/blob/93a91acacfc543a279dcb9049cd8bf90a4e2de53/services/service_runner.sh#L473-L477) مرجع اجرای ترتیبی است.
- [zram-swap رسمی](https://github.com/openwrt/openwrt/blob/v25.12.6/package/system/zram-swap/files/zram.init) همچنان مسئول فعال‌سازی و غیرفعال‌سازی Swap در Full است.
- [CPU Status Mini](https://github.com/gSpotx2f/luci-app-cpu-status-mini) و [Disks Info](https://github.com/gSpotx2f/luci-app-disks-info) برای ایدهٔ جداسازی دادهٔ کوچک از UI و بسته‌های مدیریتی بزرگ‌تر بررسی شده‌اند.
- [Hardware Dashboard](https://github.com/AliLostInTheDark/luci-app-hw-dashboard) و [Task Manager](https://github.com/rikudousennin22/luci-app-taskman) نمونهٔ پنل‌های گسترده‌تر برای مقایسهٔ دامنهٔ پایش‌اند.
- [مستندات و سورس ucode](https://github.com/ucode-lang/ucode) مرجع دسترسی مستقیم به فایل‌های هسته و قفل فایل‌اند.

مجوز سورس GPL-2.0-only و مجوز فونت وزیر OFL-1.1 است. فونت فارسی کوچک‌شده در بستهٔ ترجمهٔ Full قرار دارد. بستهٔ انتشار کلید عمومی بررسی امضا را همراه دارد. دستور `sh tools/source-archive.sh /path/to/Dvram-Cleaner-source.tar.xz` آرشیو سورس قابل‌ساخت را تولید می‌کند. تصاویر در گالری جداگانه هستند.
