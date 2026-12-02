# Dvram Cleaner

افزونهٔ مستقل LuCI برای OpenWrt 25.12. هر دو نسخه پاک‌سازی را فقط پس از تأیید کاربر اجرا می‌کنند.

| نسخه | کاربرد | مسیر در LuCI |
|---|---|---|
| **Lite** | نمایش RAM قابل‌استفاده، RAM کل، کش، Swap و OOM. پاک‌سازی دستی کش فایل، slab یا هردو. | **Status → Dvram Cleaner Lite** |
| **Full** | قابلیت‌های Lite و اطلاعات کامل، تنظیمات و کنترل‌های zram. نام بسته و مسیر نسخهٔ 1.0 برای ارتقای مستقیم حفظ شده است. | **Status → Dvram Cleaner** |

## رفتار نصب و اجرا

بسته‌ها مستقل از \`zram-swap\` هستند. نام روتر، فایل‌های تنظیمات سیستم، DNS، شبکه و رفتار Swap هنگام نصب حفظ می‌شوند. ثبت RPC با دستور صریح \`/etc/init.d/rpcd reload\` پس از نصب انجام می‌شود.

افزونهٔ حافظه daemon، Cron و نظرسنجی دوره‌ای ندارد. پردازش ucode در زمان درخواست خواندن یا اجرای عمل آغاز می‌شود. پاک‌سازی موفق با یک فاصلهٔ ۱۵ ثانیه‌ای محافظت می‌شود. دو نسخه برای جلوگیری از پاک‌سازی هم‌زمان از قفل و زمان مشترک در tmpfs استفاده می‌کنند. درخواست پاک‌سازی ابتدا \`sync\`، سپس نوشتن و بررسی flush را انجام می‌دهد و خطای واقعی را برمی‌گرداند.

در Full، کنترل‌ها وقتی در دسترس‌اند که \`zram-swap\` رسمی روی همان روتر نصب باشد. عملیات شروع، توقف، فشرده‌سازی مجدد و تغییر تنظیمات مستقل‌اند. توقف هنگام وجود صفحات Swap رد می‌شود. اندازه، الگوریتم موجود در هسته و اولویت، فقط با ذخیرهٔ صریح در System ثبت می‌شوند و برای راه‌اندازی بعدی‌اند. اگر تغییرات UCI معلق وجود دارد، درخواست ذخیره رد می‌شود. Lite وضعیت Swap و RAM را می‌خواند و تغییر zram از صفحهٔ آن در دسترس نیست.

آزادسازی کش و بازسازی آن می‌تواند موقتاً فعالیت دیسک را زیاد کند. zram هنگام جابه‌جایی صفحات مصرف CPU دارد. برای اولین بررسی کمبود حافظه، MemAvailable و خطاهای OOM را بخوانید. [مستندات drop_caches](https://docs.kernel.org/admin-guide/sysctl/vm.html#drop-caches) · [مستندات zram](https://docs.kernel.org/admin-guide/blockdev/zram.html)

## نصب APK امضاشده

از باندل انتشار، بستهٔ نسخهٔ انتخابی و کلید عمومی را به \`/tmp\` روتر منتقل کنید. برای حالت فارسی بستهٔ ترجمهٔ همان نسخه را هم بردارید. \`SHA256SUMS\` برای صحت سنجی فایل‌های باندل است.

\`\`\`sh
work="$(mktemp -d /tmp/dvram-keys.XXXXXX)"
cp /etc/apk/keys/* "$work/"
cp /tmp/dvram-cleaner-release.pem "$work/"

# Lite، نسخهٔ پیشنهادی برای کمترین حجم
apk --keys-dir "$work" add /tmp/luci-app-dvram-cleaner-lite-1.1.0-r1.apk

# ترجمهٔ فارسی Lite، اختیاری
apk --keys-dir "$work" add /tmp/luci-i18n-dvram-cleaner-lite-fa-1.1.0-r1.apk

# پس از نصب موفق و در زمان مناسب برای نشست‌های LuCI
/etc/init.d/rpcd reload
\`\`\`

برای Full، فایل‌ها به‌ترتیب \`luci-app-dvram-cleaner-1.1.0-r1.apk\` و \`luci-i18n-dvram-cleaner-fa-1.1.0-r1.apk\` هستند. Full نسخهٔ 1.0 را به‌شکل ارتقای معمول APK جایگزین می‌کند. اگر ترجمهٔ Full نسخهٔ 1.0 نصب است، دو فایل جدید Full را در **یک دستور** به APK بدهید تا وابستگی دقیق نسخهٔ ترجمه هم‌زمان ارتقا پیدا کند.

~~~sh
apk --keys-dir "$work" add /tmp/luci-app-dvram-cleaner-1.1.0-r1.apk /tmp/luci-i18n-dvram-cleaner-fa-1.1.0-r1.apk
/etc/init.d/rpcd reload
~~~

Lite نام بستهٔ جداگانه دارد. برای کمینه‌کردن فضای اشغال‌شده، بعد از تست و انتخاب Lite، بستهٔ Full و ترجمهٔ آن را در صورت نصب از System → Software حذف کنید. نصب و حذف این افزونه‌ها از وضعیت zram مستقل است.

کلیدهای رسمی و کلید عمومی انتشار در یک پوشهٔ موقت استفاده می‌شوند. تنظیمات اعتماد دائمی APK تغییر نمی‌کنند. ترجمه فقط رشته‌های افزونه را اضافه می‌کند و انتخاب زبان به تنظیمات LuCI وابسته است.

## ساخت و تست

\`\`\`sh
# اختیاری، همان کوچک‌ساز محیط ساخت انتشار
npm install --prefix /path/to/host-tools --no-audit --no-fund terser@5.51.4
export DVRAM_TERSER=/path/to/host-tools/node_modules/terser/bin/terser

sh build.sh /path/to/official-openwrt-sdk /path/to/luci-source /path/to/signing-key.pem

python3 tests/live.py --edition lite --image /path/to/openwrt-x86-64-squashfs.img \\
  --package dist/luci-app-dvram-cleaner-lite-1.1.0-r1.apk \\
  --key dist/dvram-cleaner-release.pem --output /tmp/dvram-lite-result.json
\`\`\`

ساخت روی WSL از ابزار بسته‌بندی SDK رسمی OpenWrt 25.12.6، ابزارهای LuCI و در صورت تعیین متغیر میزبان از Terser استفاده می‌کند. حالت بدون Terser از jsmin رسمی LuCI استفاده می‌کند. تولید APK به user namespace محلی نیاز دارد. تست QEMU با یک دیسک QCOW جدا و شبکهٔ محدود به میزبان انجام می‌شود. اجرای تست کامل از \`--zram-packages\`، \`--pageout\`، \`--cost-probe\` و \`--browser\` نیز پشتیبانی می‌کند.

## رفرنس طراحی

- [RamFree](https://github.com/sbwml/luci-app-ramfree) ایدهٔ رابط کوچک را دارد. ترتیب اجرای دستورها و گزارش خطا در Dvram بازنویسی شده‌اند.
- [PeDitXOS Cleanup Memory](https://github.com/peditx/PeDitXOs/blob/93a91acacfc543a279dcb9049cd8bf90a4e2de53/services/service_runner.sh#L473-L477) مرجع اجرای ترتیبی است.
- [zram-swap رسمی](https://github.com/openwrt/openwrt/blob/v25.12.6/package/system/zram-swap/files/zram.init) همچنان مسئول فعال‌سازی و غیرفعال‌سازی Swap در Full است.
- [CPU Status Mini](https://github.com/gSpotx2f/luci-app-cpu-status-mini) و [Disks Info](https://github.com/gSpotx2f/luci-app-disks-info) برای ایدهٔ جداسازی دادهٔ کوچک از UI و بسته‌های مدیریتی بزرگ‌تر بررسی شده‌اند.
- [Hardware Dashboard](https://github.com/AliLostInTheDark/luci-app-hw-dashboard) و [Task Manager](https://github.com/rikudousennin22/luci-app-taskman) نمونهٔ پنل‌های گسترده‌تر برای مقایسهٔ دامنهٔ پایش‌اند.
- [مستندات و سورس ucode](https://github.com/ucode-lang/ucode) مرجع دسترسی مستقیم به فایل‌های هسته و قفل فایل‌اند.

مجوز سورس GPL-2.0-only است. فایل خصوصی امضا جزو انتشار نیست.
