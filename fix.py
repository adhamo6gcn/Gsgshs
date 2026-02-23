#!/usr/bin/env python3
# fix.py - أداة إصلاح شاملة

import os
import shutil
import sqlite3
from datetime import datetime

def fix_all():
    print("🔧 بدء الإصلاح الشامل...")
    
    # 1. نسخ احتياطي
    if os.path.exists('bot_data.db'):
        backup_name = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        shutil.copy('bot_data.db', backup_name)
        print(f"✅ نسخة احتياطية: {backup_name}")
    
    # 2. إصلاح قاعدة البيانات
    try:
        conn = sqlite3.connect('bot_data.db')
        conn.execute('VACUUM')
        conn.close()
        print("✅ تم تفريغ قاعدة البيانات")
    except Exception as e:
        print(f"❌ فشل في إصلاح قاعدة البيانات: {e}")
    
    # 3. تنظيف الملفات المؤقتة
    try:
        for f in os.listdir('.'):
            if f.endswith('.pyc'):
                os.remove(f)
                print(f"✅ تم حذف {f}")
            elif f.endswith('.log') and os.path.getsize(f) > 10*1024*1024:  # > 10MB
                os.remove(f)
                print(f"✅ تم حذف ملف اللوق الكبير {f}")
    except Exception as e:
        print(f"❌ خطأ في تنظيف الملفات: {e}")
    
    print("🎉 تم الانتهاء من الإصلاح")

if __name__ == "__main__":
    fix_all()
