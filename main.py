import os
import requests
import json
import time
import csv
from datetime import datetime
import uuid

# ============================================
# MOZ API Configuration
# ============================================

MOZ_API_TOKEN = os.getenv("MOZ_API_TOKEN")
def check_archive(domain):
    """Archive.org'da snapshot var mı?"""
    url = f"http://archive.org/wayback/available?url={domain}"
    try:
        response = requests.get(url, timeout=5)
        data = response.json()
        
        if data.get('archived_snapshots'):
            return True
        return False
    except:
        return False

def get_moz_metrics(domain):
    """MOZ API ile domain metrics + Archive kontrolü"""
    endpoint = "https://api.moz.com/jsonrpc"
    
    headers = {
        "x-moz-token": MOZ_API_TOKEN,
        "Content-Type": "application/json"
    }
    
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "data.site.metrics.fetch",
        "params": {
            "data": {
                "site_query": {
                    "query": domain,
                    "scope": "domain"
                }
            }
        }
    }
    
    try:
        response = requests.post(endpoint, headers=headers, data=json.dumps(payload), timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            
            if "result" in data and "site_metrics" in data["result"]:
                metrics = data["result"]["site_metrics"]
                
                # Archive kontrolü
                has_archive = check_archive(domain)
                
                # TLD
                tld = '.' + domain.split('.')[-1]
                
                return {
                    "domain": domain,
                    "da": metrics.get("domain_authority", 0),
                    "pa": metrics.get("page_authority", 0),
                    "spam_score": metrics.get("spam_score", 0),
                    "linking_domains": metrics.get("root_domains_to_root_domain", 0),
                    "total_backlinks": metrics.get("pages_to_root_domain", 0),
                    "has_archive": "Yes" if has_archive else "No",
                    "tld": tld,
                    "status": "success"
                }
            else:
                return {"domain": domain, "status": "error"}
        else:
            return {"domain": domain, "status": "error"}
            
    except Exception as e:
        return {"domain": domain, "status": "error", "error": str(e)}

def parse_domains(filename):
    """Dosyadan domain oku"""
    domains = []
    with open(filename, 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if parts:
                domain = parts[0].strip().replace('}', '').replace('{', '')
                if '.' in domain and len(domain) > 3:
                    domains.append(domain)
    return domains

def check_domains():
    """Ana işlem"""
    domains = parse_domains('domains.txt')
    print(f"\n{len(domains)} domain bulundu\n")
    
    # API test
    print("MOZ API Test:")
    test = get_moz_metrics(domains[0])
    
    if test.get('status') == 'error':
        print(f"Hata: {test}")
        return
    
    print(f"✓ Başarılı: {test['domain']} - DA:{test['da']} Archive:{test['has_archive']}\n")
    print("="*80)
    
    results = []
    
    for i, domain in enumerate(domains, 1):
        print(f"[{i}/{len(domains)}] {domain:<35}", end=" ")
        
        moz = get_moz_metrics(domain)
        
        if moz.get('status') == 'success':
            da = moz.get('da', 0)
            pa = moz.get('pa', 0)
            spam = moz.get('spam_score', 100)
            archive = moz.get('has_archive', 'No')
            
            print(f"DA:{da:>2} PA:{pa:>2} Spam:{spam:>2} Arch:{archive:<3}", end="")
            
            # ==========================================================
            # FİLTRE KALDIRILDI
            # Başarılı olan her domain artık sonuçlara ekleniyor.
            # ==========================================================
            results.append(moz)
            print(" ✓ (Eklendi)")

        else:
            print(" ERROR")
        
        time.sleep(0.6)
    
    print("\n" + "="*80)
    print(f"Sonuç: {len(results)} domain bilgisi CSV'ye kaydedilecek") # Mesaj güncellendi
    print("="*80)
    
    if results:
        filename = f"all_domains_{datetime.now().strftime('%Y%m%d_%H%M')}.csv" # Dosya adı güncellendi
        
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            fieldnames = [
                'domain', 'da', 'pa', 'spam_score', 
                'linking_domains', 'total_backlinks', 
                'has_archive', 'tld'
            ]
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(results)
        
        print(f"\n✓ Kaydedildi: {filename}\n")
        
        # En iyi 15 domain
        sorted_results = sorted(results, key=lambda x: x.get('da', 0), reverse=True)
        
        print("DOMAINLER (DA Değerine Göre Sıralı):\n") # Başlık güncellendi
        print(f"{'Domain':<35} {'DA':>3} {'PA':>3} {'Spam':>5} {'Links':>6} {'Archive':>8} {'TLD':>5}")
        print("-"*80)
        
        # Listenin tamamı çok uzun olabileceğinden yine de ilk 15'ini ekrana basalım
        for d in sorted_results[:15]:
            backlink_ratio = ""
            if d.get('total_backlinks', 0) > 0:
                ratio = d.get('linking_domains', 0) / d.get('total_backlinks', 1)
                backlink_ratio = f"{ratio:.2f}"
            
            print(f"{d['domain']:<35} "
                  f"{d.get('da', 0):>3} "
                  f"{d.get('pa', 0):>3} "
                  f"{d.get('spam_score', 0):>5} "
                  f"{d.get('linking_domains', 0):>6} "
                  f"{d.get('has_archive', 'No'):>8} "
                  f"{d.get('tld', ''):>5}")
    else:
        print("\nHiçbir domain için veri alınamadı.")
if __name__ == "__main__":
    check_domains()