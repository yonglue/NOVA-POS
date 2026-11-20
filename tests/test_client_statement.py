from datetime import datetime
from sqlmodel import Session
from app.models import Client, Order

def test_download_client_statement_pdf(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as s:
        c = Client(name="PDF Client", phone="12345678")
        s.add(c)
        s.commit()
        s.refresh(c)
        
        o = Order(order_no="O1", client_name="PDF Client", client_id=c.id, operator="U", 
                  total_usd=50.0, total_bs=5000.0, bcv_rate=100.0, payment_method="Cash_USD", 
                  status="COMPLETED", payment_status="PAID", created_at=datetime.now())
        s.add(o)
        s.commit()
        cid = c.id

    # 1. 请求 PDF
    res = concurrent_client.get(f"/api/clients/{cid}/statement")
    assert res.status_code == 200
    assert "application/pdf" in res.headers["content-type"]
    # 检查返回的字节流是否是合法的 PDF 文件头
    assert res.content.startswith(b"%PDF")

    # 2. 客户不存在时应 404
    res = concurrent_client.get("/api/clients/99999/statement")
    assert res.status_code == 404
