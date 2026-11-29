[English](real-usage.md) | **中文**

# <a id="real-usage-sources-and-licences"></a>real-usage：來源與授權

`data/real-usage.jsonl` 的每份文件，以及它的來源、授權和做過的修改。每份文件的授權各自獨立；這個 repo 的 Apache-2.0 只涵蓋程式碼。類型：

- real：取自公開文件：照原樣、節錄，或拿掉了個人資料。
- template：公開的空白表單或範本，為這份 benchmark 填入虛構的值。
- generated：為這份 benchmark 撰寫；有列出來源的，那是它參考的公開資料。

| 文件 | 類型 | 來源 | 授權 | 修改 |
|---|---|---|---|---|
| INV-en-01 | template | https://www.gsa.gov/system/files/SF1034-87c.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | 來源的欄位標籤和機關抬頭只以乾淨的衍生版本保留；空白欄位填入虛構的收款人和買方資料；沒有保留來源的私人資料 |
| INV-en-02 | template | https://www.gsa.gov/system/files/GSA3708-14.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | 來源的欄位標籤只以乾淨的衍生版本保留；空白欄位填入虛構的買方和供應商資料 |
| INV-en-03 | template | https://www.building.govt.nz/assets/Uploads/building-officials/building-levy/building-levy-guidance-from-july-2024.pdf | [New Zealand Crown copyright; reproduction permitted under the source notice with attribution](https://www.building.govt.nz/about-building-performance/copyright) | 移除來源的地方議會標誌預留位置；來源的 MBIE 供應商和聯絡資訊區改成虛構的當事人；替換來源的簽名／聯絡資訊區塊 |
| INV-en-04 | template | https://raw.githubusercontent.com/anvilco/html-pdf-invoice-template/main/invoice.html | [MIT](https://raw.githubusercontent.com/anvilco/html-pdf-invoice-template/main/LICENSE) | 移除遠端的 Anvil 標誌和愛心圖片網址；替換範例的客戶、地址和銀行資料 |
| INV-en-05 | template | https://raw.githubusercontent.com/sparksuite/simple-html-invoice-template/master/invoice.html | [MIT](https://github.com/sparksuite/simple-html-invoice-template/blob/master/LICENSE) | 移除遠端的 SparkSuite 標誌網址；替換範例的聯絡和付款資料 |
| INV-en-07 | template | https://raw.githubusercontent.com/PeterMue/easy-invoice/main/index.html | [MIT](https://raw.githubusercontent.com/PeterMue/easy-invoice/main/LICENSE) | 替換德文範例中的人名、地址、銀行、電子郵件和電話；本機轉換時省略互動式腳本 |
| INV-en-10 | template | https://www.gsa.gov/system/files/SF1113-86a.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | 來源的機關名稱和空白格標籤只以乾淨的衍生版本保留；空白欄位填入虛構的承運人和買方資料 |
| INV-en-11 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含第三方標誌、聯絡資訊、簽名或外部素材 |
| INV-en-12 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含第三方標誌、聯絡資訊、簽名或外部素材 |
| INV-en-13 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含私人聯絡資訊、簽名、標誌或第三方素材 |
| INV-en-14 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含私人聯絡資訊、簽名、標誌或第三方素材 |
| INV-en-15 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含私人聯絡資訊、簽名、標誌或第三方素材 |
| INV-zh-TW-01 | template | https://gazette.nat.gov.tw/EG_FileManager/eguploadpub/eg032071/ch04/type2/gov30/num8/Eg.pdf | [Taiwan official regulation annex, Copyright Act Article 9](https://www.tipo.gov.tw/tw/copyright/694-17733.html) | 遮蓋來源的政府公報頁首／頁尾和範例發票數值；移除來源的商家標誌預留位置和簽名區 |
| INV-zh-TW-02 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含私人聯絡資訊、簽名、標誌或第三方素材 |
| INV-zh-TW-03 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含私人聯絡資訊、簽名、標誌或第三方素材 |
| INV-zh-TW-04 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含私人聯絡資訊、簽名、標誌或第三方素材 |
| INV-zh-TW-05 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含私人聯絡資訊、簽名、標誌或第三方素材 |
| INV-zh-CN-01 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含真實的納稅主體、QR code、簽名、標誌或第三方素材 |
| RCT-en-01 | real | https://upload.wikimedia.org/wikipedia/commons/f/fb/Alexander%27s_Supermarket_receipt%2C_late_twentieth_century.tif | [CC0 1.0](https://commons.wikimedia.org/wiki/File:Alexander%27s_Supermarket_receipt,_late_twentieth_century.tif#Licensing) | 轉成 PNG 時移除 TIFF 的 XMP metadata；只保留 TIFF 的第一格畫面；人工目視檢查：沒有需要遮蓋的私人聯絡資訊或簽名 |
| RCT-en-02 | template | https://github.com/hanshan0228/receipt-templates/blob/main/templates/thermal-80mm.html | [MIT](https://github.com/hanshan0228/receipt-templates) | - |
| RCT-en-03 | template | https://github.com/hanshan0228/receipt-templates/blob/main/templates/restaurant-guest-check.html | [MIT](https://github.com/hanshan0228/receipt-templates) | - |
| RCT-en-04 | template | https://github.com/hanshan0228/receipt-templates/blob/main/templates/taxi-cab-receipt.html | [MIT](https://github.com/hanshan0228/receipt-templates) | - |
| RCT-en-05 | template | https://github.com/hanshan0228/receipt-templates/blob/main/templates/hotel-folio-receipt.html | [MIT](https://github.com/hanshan0228/receipt-templates) | - |
| RCT-en-06 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| RCT-en-07 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| RCT-zh-TW-01 | real | https://upload.wikimedia.org/wikipedia/commons/c/cc/San-Byte_Creative_uniform_invoice_NM20097350.jpg | [CC BY-SA 3.0](https://commons.wikimedia.org/wiki/File:San-Byte_Creative_uniform_invoice_NM20097350.jpg#Licensing) | 遮蓋右下角的賣方印章（第三方公司名稱、統一編號、電話、地址和印鑑）；遮蓋底部可能的手寫簽名或記號；移除來源 MPO 檔的其他畫面，只保留第一張圖片；移除 EXIF、MP 和 XMP metadata |
| RCT-zh-TW-02 | real | https://upload.wikimedia.org/wikipedia/commons/f/f2/7-Eleven_Ciai_Store_e-invoice_KM14875380.jpg | [CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:7-Eleven_Ciai_Store_e-invoice_KM14875380.jpg#Licensing) | 遮蓋上方第三方的 7-ELEVEN 名稱和標誌；移除來源 MPO 檔的其他畫面，只保留第一張圖片；移除 EXIF、MP 和 XMP metadata |
| RCT-zh-TW-03 | template | https://www.moj.gov.tw/media/34522/%E7%A9%BA%E7%99%BD%E9%A0%98%E6%93%9A-%E5%90%AB%E6%94%AF%E7%A5%A8%E5%8F%8A%E5%8C%AF%E7%A5%A8%E8%99%9F%E7%A2%BC%E7%89%88.pdf?mediaDL=true | [Taiwan Open Government Data License 1.0](https://www.moj.gov.tw/2807/2817/33911/) | - |
| RCT-zh-TW-04 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| RCT-zh-TW-05 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| RCT-zh-CN-01 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| PO-en-01 | template | https://www.gsa.gov/cdnstatic/SF1449-21.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | - |
| PO-en-02 | template | https://www.gpo.gov/docs/default-source/forms-standards-pdf-files/form2511-r.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | - |
| PO-en-03 | template | https://www.gsa.gov/system/files/SF33-22.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | - |
| PO-en-04 | template | https://raw.githubusercontent.com/fatiboams/business-document-templates/main/templates/quotation.html | [MIT](https://raw.githubusercontent.com/fatiboams/business-document-templates/main/LICENSE) | - |
| PO-en-05 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| PO-en-06 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| PO-en-07 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| PO-en-08 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| PO-en-09 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| STMT-en-01 | template | https://files.consumerfinance.gov/f/documents/cfpb_building_block_activities_sample-credit-card-statement_handout.pdf | [CFPB public domain](https://www.consumerfinance.gov/privacy/website-privacy-policy/) | 遮蓋來源的 CFPB 標誌和學生講義頁尾；移除來源範例的姓名、地址、帳號和電話號碼 |
| STMT-en-02 | template | https://files.consumerfinance.gov/eregulations/ER22DE11.029-1.png | [CFPB public domain](https://www.consumerfinance.gov/privacy/website-privacy-policy/) | 遮蓋來源範例的帳戶／日期數值，交易明細改成虛構的值 |
| STMT-en-03 | template | https://portal.ct.gov/-/media/dmhas/skillbuilding/moneysmartmodule3checkitoutparticipantguidepdf.pdf?la=en | [FDIC federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | 遮蓋範例的銀行、姓名、地址和帳號；遮蓋轉換後考卷頁面上的 FDIC Money Smart 頁尾 |
| STMT-en-05 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| STMT-en-06 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| STMT-en-07 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| STMT-en-08 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| STMT-en-10 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| STMT-zh-TW-01 | template | https://www.cbc.gov.tw/tw/dl-207314-92df82aff0cb468186fa1617e7fb3292.html | [Taiwan Open Government Data License 1.0](https://www.cbc.gov.tw/tw/cp-307-36676-DE020-1.html) | - |
| STMT-zh-TW-02 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| UTIL-en-01 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含真實的客戶、聯絡資訊、簽名、標誌或第三方素材 |
| UTIL-en-02 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含真實的客戶、聯絡資訊、簽名、標誌或第三方素材 |
| UTIL-zh-TW-01 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 不含真實的客戶、聯絡資訊、簽名、標誌、QR code 或第三方素材 |
| EXP-en-01 | template | https://www.gsa.gov/system/files/OF1012-16c.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | SSN、郵寄地址、電話和簽名欄位留白；來源沒有個人簽名 |
| EXP-zh-TW-01 | template | https://www.dgpa.gov.tw/FileConversion?filename=site/files/202011/f5b2ceee-7308-4c3e-aaba-a9368e2d301f.docx&name=%E5%9C%8B%E5%85%A7%E5%87%BA%E5%B7%AE%E6%97%85%E8%B2%BB%E5%A0%B1%E5%91%8A%E8%A1%A8.docx&nfix=pdf | [Taiwan Open Government Data License 1.0](https://www.dgpa.gov.tw/archive?uid=75) | 來源是空白表單，沒有私人姓名、地址、電話號碼或簽名；只填入虛構的值 |
| SHIP-en-01 | template | https://www.cbp.gov/sites/default/files/2025-06/cbp_form_7512.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | 遮蓋左上角的 CBP 徽章／標誌；來源沒有私人的聯絡資料或簽名；填入的值全部是虛構的 |
| SHIP-en-02 | template | https://www.gsa.gov/system/files/SF_1103.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | 來源沒有私人的聯絡資料、簽名或第三方標誌 |
| SHIP-en-03 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| SHIP-en-04 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| SHIP-zh-TW-03 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| PAY-en-01 | template | https://www.nfc.usda.gov/epps_demo/Forms/epel_sample_masked.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | 移除：來源範例的員工姓名和郵寄地址；移除：來源範例的識別碼、銀行代碼和銀行撥款項目；移除：來源範例的日期、薪資金額、行政代碼和假期餘額 |
| PAY-en-02 | template | https://corpweb1.dfas.mil/askDFAS/resources/help/LES%20Sample.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | 移除：原始範例的員工姓名、SSN 末碼、日期和金融機構名稱；移除：原始範例的稅額、收入、扣款、撥款和休假項目 |
| PAY-en-03 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| PAY-zh-TW-02 | template | https://www.klcg.gov.tw/wSite/public/Attachment/035/f1775030820246.odt | [Taiwan Open Government Data License 1.0](https://www.klcg.gov.tw/tw/klcg1/3259-110276.html) | - |
| TAX-en-01 | template | https://www.irs.gov/pub/irs-prior/f1116--2025.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | - |
| TAX-en-02 | template | https://www.irs.gov/pub/irs-prior/f5329--2025.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | - |
| TAX-en-03 | template | https://www.irs.gov/pub/irs-prior/f8606--2025.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | - |
| TAX-en-04 | template | https://www.irs.gov/pub/irs-prior/f8889--2025.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | - |
| INS-en-02 | template | https://www.vba.va.gov/pubs/forms/VBA-29-4125-ARE.pdf | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | - |
| INS-en-03 | real | https://www.govinfo.gov/content/pkg/CFR-2025-title44-vol1/xhtml/CFR-2025-title44-vol1-part61.html | [US federal public domain](https://uscode.house.gov/us/usc/t17/s105/) | - |
| INS-en-04 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| INS-en-05 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| PAY-zh-TW-03 | template | https://www.mol.gov.tw/media/5tjptbas/%E5%8B%9E%E5%8B%95%E5%9F%BA%E6%BA%96%E6%B3%95%E7%AC%AC23%E6%A2%9D%E7%AC%AC1%E9%A0%85-%E5%B7%A5%E8%B3%87%E5%90%84%E9%A0%85%E7%9B%AE%E8%A8%88%E7%AE%97%E6%96%B9%E5%BC%8F%E6%98%8E%E7%B4%B0-%E4%B9%8B%E5%8F%83%E8%80%83%E4%BE%8B.pdf?mediaDL=true | [Taiwan Open Government Data License 1.0](https://www.mol.gov.tw/2578/2584/3276/post) | - |
| AGR-EN-01 | template | https://commonpaper.com/standards/mutual-nda/ | [CC BY 4.0](https://commonpaper.com/standards) | - |
| AGR-EN-02 | template | https://commonpaper.com/standards/terms-of-service/ | [CC BY 4.0](https://commonpaper.com/standards) | - |
| AGR-EN-03 | template | https://commonpaper.com/standards/data-processing-agreement/ | [CC BY 4.0](https://commonpaper.com/standards) | - |
| AGR-EN-04 | template | https://commonpaper.com/standards/cloud-service-agreement/ | [CC BY 4.0](https://commonpaper.com/standards) | - |
| AGR-EN-05 | template | https://commonpaper.com/standards/service-level-agreement/ | [CC BY 4.0](https://commonpaper.com/standards) | - |
| AGR-EN-15 | template | https://raw.githubusercontent.com/CommonPaper/BAA/main/BAA.md | [CC BY 4.0](https://raw.githubusercontent.com/CommonPaper/BAA/main/README.md) | - |
| AGR-EN-07 | template | https://commonpaper.com/standards/professional-services-agreement/ | [CC BY 4.0](https://commonpaper.com/standards) | - |
| AGR-EN-08 | template | https://commonpaper.com/standards/design-partner-agreement/ | [CC BY 4.0](https://commonpaper.com/standards) | - |
| AGR-EN-09 | template | https://commonpaper.com/standards/partnership-agreement/ | [CC BY 4.0](https://commonpaper.com/standards) | - |
| AGR-EN-10 | template | https://commonpaper.com/standards/software-license-agreement/ | [CC BY 4.0](https://commonpaper.com/standards) | - |
| AGR-EN-11 | template | https://commonpaper.com/documents/common-paper-one-way-nda-docx | [CC BY 4.0](https://commonpaper.com/documents/one-way-nda) | - |
| AGR-TW-01 | template | https://www.tipo.gov.tw/wSite/public/Attachment/006/f1746517129932.docx | [Taiwan Open Government Data License 1.0](https://www.tipo.gov.tw/tw/tipo1/36-17871.html) | - |
| AGR-TW-02 | template | https://www.tipo.gov.tw/wSite/public/Attachment/006/f1746517130120.docx | [Taiwan Open Government Data License 1.0](https://www.tipo.gov.tw/tw/tipo1/36-17871.html) | - |
| AGR-TW-03 | template | https://www.tipo.gov.tw/wSite/public/Attachment/006/f1746517130344.docx | [Taiwan Open Government Data License 1.0](https://www.tipo.gov.tw/tw/tipo1/36-17871.html) | - |
| LEA-EN-03 | template | https://www.gov.wales/sites/default/files/publications/2024-01/model-written-statement-periodic-standard-contract.pdf | [UK OGL v3.0](https://www.gov.wales/copyright-statement) | - |
| LEA-EN-02 | template | https://www.hud.gov/sites/dfiles/OCHCO/documents/90105a.pdf | [US federal public domain, 17 USC §105](https://www.govinfo.gov/link/uscode/17/105) | - |
| LEA-TW-01 | template | https://opdadm.moi.gov.tw/api/v1/no-auth/resource/api/dataset/EFC9D29C-7A1D-4846-8988-5E32123F0F84/resource/1AD7E223-04C2-4092-9370-6EBEFC5E45B5/download | [Taiwan Open Government Data License 1.0](https://data.gov.tw/dataset/178757) | - |
| LEA-TW-02 | template | https://opdadm.moi.gov.tw/api/v1/no-auth/resource/api/dataset/0C961670-1E26-40ED-A14C-C23D9FD7EA62/resource/C36B79B9-ABBB-4AE6-B279-AA6EB8D1DC12/download | [Taiwan Open Government Data License 1.0](https://data.gov.tw/dataset/178756) | - |
| LEA-TW-03 | template | https://www-ws.gov.taipei/Download.ashx?icon=..pdf&n=6Ie65YyX5biC5biC5pyJ5YWs55So5oi%2F5Zyw56ef6LOD5aWR57SE56%2BE5pys77yI55Sz6KuL56ef55So54mI5pys77yJLnBkZg%3D%3D&u=LzAwMS9VcGxvYWQvMzc1L3JlbGZpbGUvNDY2OTkvOTE0NjIzMC9lNDVkZDM4Yi05NjkzLTQxNjYtYWVlNS01NmRjYmEzNmY2NjYucGRm | [Taiwan Open Government Data License 1.0](https://www.gov.taipei/News_Content.aspx?n=10FDEA7683714512&s=3B6C92FD22C01611&sms=AA987E1C50412097) | - |
| GOV-EN-01 | template | https://www.ird.govt.nz/-/media/project/ir/home/documents/forms-and-guides/ir300---ir399/ir330/ir330.pdf?modified=20250413222310 | [CC BY 4.0](https://www.ird.govt.nz/about-this-site/conditions-of-use/copyright) | 從公開素材移除 IRD 的刊頭／標誌 |
| GOV-EN-02 | template | https://www.nsw.gov.au/sites/default/files/2024-11/apply-for-birth-certificate.pdf | [CC BY 4.0](https://www.nsw.gov.au/nsw-government/about-website/copyright) | 從公開素材移除 NSW 的徽章／標誌 |
| GOV-EN-03 | template | https://beta.dol.gov/system/files/media/forms-posters/forms/WH-381_0.pdf | [US federal public domain, 17 USC §105](https://beta.dol.gov/about/notices/website-content-and-publication-practices/public-domain-copyright-trademarks-patents) | - |
| GOV-EN-04 | template | https://www.fisheries.noaa.gov/s3/2025-06/application-for-federal-fisheries-permit-akro-noaa-fisheries.pdf | [US federal public domain, 17 USC §105](https://www.govinfo.gov/link/uscode/17/105) | - |
| GOV-EN-05 | real | https://files.consumerfinance.gov/f/documents/cfpb_synchrony_order-terminating-consent-order_2025-05.pdf | [US federal public domain, 17 USC §105](https://www.consumerfinance.gov/privacy/website-privacy-policy/) | 移除法官／機關的簽名區塊；移除個人簽名痕跡；省略第三方的頁面周邊元素 |
| GOV-TW-01 | template | https://www.boca.gov.tw/dl-90-0c7abe2fb1d24a5d9553bba968605ffe.html | [Taiwan Open Government Data License 1.0](https://www.boca.gov.tw/cp-341-630-2b11c-1.html) | - |
| GOV-TW-05 | real | https://ca.gov.taipei/News_Content.aspx?n=F06287D63E2063CF&s=85020A691221ACEA&sms=C7838913792847F1 | [Taiwan Open Government Data License 1.0](https://www.gov.taipei/News_Content.aspx?n=10FDEA7683714512&s=3B6C92FD22C01611&sms=AA987E1C50412097) | 省略網站導覽和聯絡／頁尾資訊 |
| GOV-TW-03 | template | https://www.bli.gov.tw/files/24234 | [Taiwan Open Government Data License 1.0](https://www.bli.gov.tw/0016052.html) | 替換來源範例中所有的個人姓名和身分證號；替換電話、地址、銀行識別資料；省略手寫簽名和公司印章 |
| GOV-TW-04 | real | https://uro.gov.taipei/News_Content.aspx?n=9CAC69257CFAC70E&s=87FE50B52A67F152 | [Taiwan Open Government Data License 1.0](https://www.gov.taipei/News_Content.aspx?n=10FDEA7683714512&s=3B6C92FD22C01611&sms=AA987E1C50412097) | 省略網站導覽和頁尾的聯絡資訊 |
| GOV-CN-01 | real | https://www.mee.gov.cn/zcwj/gwywj/202605/t20260514_1152263.shtml | [PRC Copyright Law Article 5 official-document exclusion](https://wb.flk.npc.gov.cn/flfg/PDF/3d00c03d87cf4863878081a3e1b54638.pdf) | 省略網站導覽、作者 metadata 和聯絡／頁尾內容 |
| PRO-EN-01 | real | https://www.find-tender.service.gov.uk/Notice/010151-2026/PDF | [UK OGL v3.0, published notice data](https://www.gov.uk/government/publications/procurement-act-2023-short-guides/buyers-and-suppliers-how-to-use-the-central-digital-platform-the-enhanced-find-a-tender-service-html) | 移除私人聯絡人姓名、電子郵件和電話欄位；省略第三方的頁面周邊元素 |
| PRO-EN-02 | real | https://www.find-tender.service.gov.uk/Notice/009921-2026/PDF | [UK OGL v3.0, published notice data](https://www.gov.uk/government/publications/procurement-act-2023-short-guides/buyers-and-suppliers-how-to-use-the-central-digital-platform-the-enhanced-find-a-tender-service-html) | 移除私人聯絡人姓名、電子郵件和電話欄位；省略第三方的頁面周邊元素 |
| PRO-EN-03 | real | https://www.find-tender.service.gov.uk/Notice/004986-2026/PDF | [UK OGL v3.0, published notice data](https://www.gov.uk/government/publications/procurement-act-2023-short-guides/buyers-and-suppliers-how-to-use-the-central-digital-platform-the-enhanced-find-a-tender-service-html) | 移除私人聯絡人姓名、電子郵件和電話欄位；省略第三方的頁面周邊元素 |
| PRO-EN-04 | real | https://www.find-tender.service.gov.uk/Notice/016598-2026/PDF | [UK OGL v3.0, published notice data](https://www.gov.uk/government/publications/procurement-act-2023-short-guides/buyers-and-suppliers-how-to-use-the-central-digital-platform-the-enhanced-find-a-tender-service-html) | 移除私人聯絡人姓名、電子郵件和電話欄位；省略第三方的頁面周邊元素 |
| PRO-EN-05 | real | https://www.find-tender.service.gov.uk/Notice/014984-2026/PDF | [UK OGL v3.0, published notice data](https://www.gov.uk/government/publications/procurement-act-2023-short-guides/buyers-and-suppliers-how-to-use-the-central-digital-platform-the-enhanced-find-a-tender-service-html) | 移除私人聯絡人姓名、電子郵件和電話欄位；省略第三方的頁面周邊元素 |
| PRO-EN-06 | real | https://www.find-tender.service.gov.uk/Notice/017224-2026/PDF | [UK OGL v3.0, published notice data](https://www.gov.uk/government/publications/procurement-act-2023-short-guides/buyers-and-suppliers-how-to-use-the-central-digital-platform-the-enhanced-find-a-tender-service-html) | 移除私人聯絡人姓名、電子郵件和電話欄位；省略第三方的頁面周邊元素 |
| CRT-EN-01 | real | https://www.justice.gov/atr/media/1404141/dl | [US federal public domain, agency-authored filing](https://www.justice.gov/legalpolicies) | 移除：電子 /s/ 簽名；移除：簽署律師的電子郵件地址；移除：簽署律師的直撥電話和傳真號碼；移除：簽名區塊中律師的郵寄地址、姓名和律師登錄號 |
| CRT-EN-02 | real | https://www.justice.gov/atr/media/1402381/dl | [US federal public domain, agency-authored filing](https://www.justice.gov/legalpolicies) | 移除：電子 /s/ 簽名；移除：簽署律師的電子郵件地址；移除：簽署律師的直撥電話和傳真號碼；移除：簽名區塊中律師的郵寄地址、姓名和律師登錄號 |
| CRT-EN-03 | real | https://www.justice.gov/atr/media/1461346/dl | [US federal public domain, agency-authored filing](https://www.justice.gov/legalpolicies) | 移除：律師的電話號碼、傳真號碼和電子郵件地址；移除：律師的郵寄地址；移除：電子 /s/ 簽名；移除：簽署區塊中律師的地址、電話號碼、傳真號碼和電子郵件地址；移除：電子 /s/ 簽名和相關的證明頁 |
| REG-EN-01 | real | https://d4bf66bykfyaf.cloudfront.net/corporations-active-cbca-en.csv | [Open Government Licence – Canada](https://open.canada.ca/data/dataset/0032ce54-c5dd-4b66-99a0-320a7b5e99f2) | - |
| REG-EN-03 | real | https://api.gleif.org/api/v1/lei-records/HWUPKR0MPOU8FGXBT394 | [CC0 1.0](https://www.gleif.org/en/meta/lei-data-terms-of-use) | - |
| REG-TW-01 | real | https://data.gcis.nat.gov.tw/od/file?oid=A1B5F58E-F312-47FF-8F77-624A5E281139 | [Taiwan Open Government Data License 1.0](https://data.gov.tw/dataset/26260) | - |
| MED-EN-01 | template | https://www.cms.gov/files/document/11819-sample-explanation-benefits-508.pdf | [US federal public domain, 17 USC §105](https://www.govinfo.gov/link/uscode/17/105) | CMS 範例中的會員資料；CMS 範例中的理賠金額 |
| MED-EN-02 | template | https://www.cms.gov/medicare/medicare-general-information/msn/downloads/sample-part-a-medicare-summary-notice.pdf | [US federal public domain, 17 USC §105](https://www.govinfo.gov/link/uscode/17/105) | CMS 範例中的會員資料；CMS 範例中的醫療機構和理賠資料 |
| MED-EN-03 | template | https://www.cms.gov/files/zip/cy-2026-part-d-eob.zip | [US federal public domain, 17 USC §105](https://www.govinfo.gov/link/uscode/17/105) | CMS 虛構的會員和保險方案；CMS 範例中的處方金額 |
| MED-EN-04 | template | https://hl7.org/fhir/R5/diagnosticreport-example.html | [CC0 1.0](https://hl7.org/fhir/license.html) | 把公開範例中的人物、病歷號碼、發出日期和數值換成虛構的對應資料 |
| MED-EN-05 | template | https://hl7.org/fhir/R5/medicationrequestexample2.html | [CC0 1.0](https://hl7.org/fhir/license.html) | 把範例中的病人和醫療人員姓名，以及資源、病人、醫療人員、就診和藥品識別碼換成虛構的值 |
| MED-EN-06 | generated | https://hl7.org/fhir/uv/fhir-clinical-document/en/Composition-clinical-document-composition-example1.html | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| MED-EN-07 | generated | https://www.govinfo.gov/app/details/CFR-2025-title42-vol5/CFR-2025-title42-vol5-sec493-1291 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| MED-EN-08 | generated | https://www.gov.uk/government/publications/hospital-discharge-and-community-support-guidance/hospital-discharge-and-community-support-guidance | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| MED-EN-09 | generated | https://www.va.gov/vhapublications/ViewPublication.asp?pub_ID=10045 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| MED-TW-01 | generated | https://dep.mohw.gov.tw/doma/lp-4030-106-1-20.html | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| MED-TW-02 | template | https://www.mohw.gov.tw/dl-46563-bef48dc7-9af2-41e7-92a5-24333c1dca72.html | [Taiwan Open Government Data License 1.0](https://www.mohw.gov.tw/www/cp-81-155-1.html) | 替換原始範例的姓名、病歷號碼和醫療機構；替換原始範例的病史和用藥 |
| MED-TW-03 | template | https://www.nhi.gov.tw/ch/dl-7153-4606b76915af4b2190bc98b5a64b1401-1.pdf | [Taiwan Open Government Data License 1.0](https://www.nhi.gov.tw/ch/cp-4379-5d212-3280-1.html) | 病人和醫療機構識別碼用測試值；簽名和銀行欄位留白 |
| FIN-EN-01 | real | https://www.sec.gov/Archives/edgar/data/1376986/000137698626000041/tve-20260930.htm | [SEC EDGAR public filing reuse policy](https://www.sec.gov/files/about/webmaster-faq.htm) | 移除：來源申報文件結尾的電子簽署區塊 |
| FIN-EN-02 | real | https://www.sec.gov/Archives/edgar/data/1046179/000162828026025362/tsm-20251231.htm | [SEC EDGAR public filing reuse policy](https://www.sec.gov/files/about/webmaster-faq.htm) | 移除：列名的聯絡人區塊，包括電話、電子郵件和郵寄地址；移除：選取章節以外的電子簽名 |
| FIN-EN-03 | real | https://www.sec.gov/Archives/edgar/data/89089/000008908926000098/sci-9302026x10q.pdf | [SEC EDGAR public filing reuse policy](https://www.sec.gov/files/about/webmaster-faq.htm) | 移除：電子簽名區塊隨節錄範圍外的頁面一起省略 |
| FIN-EN-04 | real | https://www.sec.gov/Archives/edgar/data/1847590/000114036126042465/ef20085004_8k.htm | [SEC EDGAR public filing reuse policy](https://www.sec.gov/files/about/webmaster-faq.htm) | 移除：電子簽署區塊隨後面的項目一起省略 |
| FIN-EN-05 | real | https://www.sec.gov/Archives/edgar/data/1342874/000134287426000052/a2026septernium6-k.htm | [SEC EDGAR public filing reuse policy](https://www.sec.gov/files/about/webmaster-faq.htm) | 移除：附函上的電子簽名區塊沒有收進節錄 |
| FIN-EN-06 | real | https://www.sec.gov/Archives/edgar/data/1009001/000119312526116229/d34605d40f.htm | [SEC EDGAR public filing reuse policy](https://www.sec.gov/files/about/webmaster-faq.htm) | 移除：個人送達代理人區塊，包括姓名、郵寄地址和電話；移除：簽名章節不在節錄範圍內 |
| FIN-EN-07 | real | https://www.sec.gov/Archives/edgar/data/1815442/000119312526472631/d159724d424b5.htm | [SEC EDGAR public filing reuse policy](https://www.sec.gov/files/about/webmaster-faq.htm) | 移除：引用的公開說明書標誌圖片沒有放進 HTML 轉換結果 |
| FIN-EN-08 | real | https://www.sec.gov/Archives/edgar/data/2041900/000119312526411864/d129691dncsr.htm | [SEC EDGAR public filing reuse policy](https://www.sec.gov/files/about/webmaster-faq.htm) | 移除：列名的送達代理人區塊，包括轉交地址；移除：節錄範圍外的簽名和證明區塊 |
| FIN-TW-01 | real | https://ws.cpc.com.tw/Download.ashx?n=5Lit5rK5KDEzMjgpLTExM%2BW5tOW6puiCoeadseacg%2BW5tOWgsS3moLjlrprniYhf5Y676IOMLnBkZg%3D%3D&u=LzAwMS9VcGxvYWQvMS9yZWxmaWxlLzg5ODAvMTEwOTMxL2EwODYyNWJiLTE0ZDItNDZkNi04YjNmLTk4MDNjYTExYjgxYi5wZGY%3D | [Taiwan Open Government Data License 1.0](https://www.cpc.com.tw/cp.aspx?n=2559) | - |
| FIN-TW-02 | real | https://www.taisugar.com.tw/upload/UserFiles/Forms/967/638816206097532845.pdf | [CC0 1.0, publisher release with stated exceptions](https://www.taisugar.com.tw/chinese/CP.aspx?n=10188&s=1843) | 移除：經濟部標誌和封面照片，省略封面頁；移除：發言人和副發言人的電話號碼與電子郵件地址，省略聯絡頁 |
| FIN-TW-04 | real | https://www.twport.com.tw/fapi/AttFile?id=15141&l=1&type=AttFile | [Taiwan Open Government Data License 1.0](https://www.twport.com.tw/zh-TW/WebInfo/Articles?a=196) | - |
| HR-EN-01 | template | https://www.acas.org.uk/sites/default/files/2026-07/template-job-offer-letter-cover-letter.docx | [UK OGL v3.0](https://www.acas.org.uk/copyright) | - |
| HR-EN-02 | template | https://www.opm.gov/media/dxrbwvmb/declaration-for-federal-employment-optional-form-august-2023.pdf | [US federal public domain, 17 USC §105](https://www.govinfo.gov/link/uscode/17/105) | 範例的申請人資料；範例的識別碼 |
| HR-TW-01 | template | https://www.bli.gov.tw/Files/10263 | [Taiwan Open Government Data License 1.0](https://www.bli.gov.tw/0016052.html) | 身分證號用測試值；投保單位代號用測試值 |
| HR-TW-02 | template | https://www.bli.gov.tw/files/24420 | [Taiwan Open Government Data License 1.0](https://www.bli.gov.tw/0016052.html) | 統一編號用測試值；銀行帳戶用測試資料；簽名欄位留白 |
| em02 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| em03 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| em04 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| em05 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| em06 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| em07 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| em08 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| em09 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| em10 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| em11 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| em12 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| su02 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| su03 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| su04 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| su05 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| su06 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| su07 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| su08 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| pr01 | real | https://www.energystar.gov/productfinder/product/certified-computers/details/4576962/export/pdf | [US federal public domain, EPA data](https://edg.epa.gov/EPA_Data_License.html) | 移除：ENERGY STAR 認證的頁首／標誌文字；移除：擷取時間戳記 |
| pr02 | real | https://www.energystar.gov/productfinder/product/certified-residential-dishwashers/details/4005674/export/pdf/download | [US federal public domain, EPA data](https://edg.epa.gov/EPA_Data_License.html) | 移除：ENERGY STAR 認證的頁首／標誌文字；移除：擷取時間戳記 |
| pr03 | real | https://www.energystar.gov/productfinder/product/certified-residential-refrigerators/details/2303338/export/pdf | [US federal public domain, EPA data](https://edg.epa.gov/EPA_Data_License.html) | 移除：ENERGY STAR 認證的頁首／標誌文字；移除：擷取時間戳記 |
| pr04 | real | https://wiki.seeedstudio.com/Solar_Charger_Shield/ | [CC BY-SA 3.0, Seeed documentation](https://wiki.seeedstudio.com/Solar_Charger_Shield/) | 移除：頁面導覽、頁尾、流量分析、腳本和圖片元素；移除：預留的程式／示範程式碼和外部原始碼附件 |
| pr05 | real | https://www.taisugar.com.tw/DownLoadDataRow.ashx?DataRow=8 | [Taiwan Open Government Data License 1.0](https://data.gov.tw/dataset/101667) | 移除：沒選到的資料集列、HTML 標記和無關的欄位 |
| pr06 | real | https://www.taisugar.com.tw/DownLoadDataRow.ashx?DataRow=8 | [Taiwan Open Government Data License 1.0](https://data.gov.tw/dataset/101667) | 移除：沒選到的資料集列、HTML 標記和無關的欄位 |
| pr07 | real | https://www.taisugar.com.tw/DownLoadDataRow.ashx?DataRow=8 | [Taiwan Open Government Data License 1.0](https://data.gov.tw/dataset/101667) | 移除：沒選到的資料集列、HTML 標記和無關的欄位 |
| pr08 | real | https://www.taisugar.com.tw/DownLoadDataRow.ashx?DataRow=8 | [Taiwan Open Government Data License 1.0](https://data.gov.tw/dataset/101667) | 移除：沒選到的資料集列、HTML 標記和無關的欄位 |
| pr09 | real | https://wiki.seeedstudio.com/cn/Lipo_Rider_V1.1/ | [CC BY-SA 3.0, Seeed documentation](https://wiki.seeedstudio.com/cn/Lipo_Rider_V1.1/) | 移除：頁面導覽、頁尾、流量分析、腳本和圖片元素；移除：資源 ZIP 附件和外部圖片素材 |
| rg01 | real | https://www.gov.uk/guidance/record-information-about-data-sets-you-share-with-others | [UK Open Government Licence v3.0](https://www.gov.uk/guidance/record-information-about-data-sets-you-share-with-others) | 移除：GOV.UK 導覽、cookie 橫幅、流量分析、意見回饋表單和頁尾 |
| rg02 | real | https://data.govt.nz/assets/Uploads/Data-content-standards/Person-name-data-standard.pdf | [CC BY 4.0, Crown attribution](https://data.govt.nz/toolkit/data-standards/mandated-standards-register/person-name-standard) | 移除：說明姓名格式的示意圖和範例姓名；移除：說明姓名格式的幾張示意圖和範例姓名；移除：Creative Commons 授權標誌圖片 |
| rg03 | real | https://www.usgs.gov/survey-manual/5026-fundamental-science-practices-scientific-data-management-lifecycle | [US federal public domain, USGS-authored text](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) | 移除：USGS 導覽、腳本、頁尾和圖片元素；移除：核准官員的電子簽名行 |
| rg04 | real | https://www.nesdis.noaa.gov/s3/2025-07/Data-Management-Planning-Procedural-Directive-v2-0-1.pdf | [US federal public domain, NOAA-authored directive](https://www.noaa.gov/office-education/outreach-communication/faq) | 移除：重複出現的 NOAA 頁首和文字層頁尾；移除：NOAA 員工支援信箱地址；移除：NOAA 規章問題信箱地址；移除：電子簽名區塊和簽署人姓名 |
| mt01 | real | https://www.gov.uk/government/publications/dfe-senior-management-meetings/board-meeting-17-july-2025 | [UK Open Government Licence v3.0](https://www.gov.uk/government/publications/dfe-senior-management-meetings/board-meeting-17-july-2025) | 移除 GOV.UK 導覽、cookie／問卷控制項、頁尾連結和公開聯絡表單文字；沒有保留私人聯絡資訊 |
| mt02 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| mt03 | generated | 為這份 benchmark 撰寫 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | - |
| nw01 | real | https://www.bls.gov/news.release/archives/empsit_01092026.htm | [US federal public domain, BLS release](https://www.bls.gov/opub/copyright-information.htm) | 移除 BLS 技術和媒體聯絡人的姓名、電話號碼和電子郵件地址；只保留新聞稿文字和選取的表格 |
| nw02 | real | https://www.forest.gov.tw/news/0079719 | [Taiwan Open Government Data License 1.0, agency-authored text](https://www.forest.gov.tw/Forest/opendata) | 移除網站導覽、社群按鈕、圖片和公開／私人聯絡小工具；保留機關撰寫的新聞稿文字和列名的住宿業者 |
| nw03 | real | https://www.forest.gov.tw/news/0079712 | [Taiwan Open Government Data License 1.0, agency-authored text](https://www.forest.gov.tw/Forest/opendata) | 移除網站導覽、社群按鈕、圖片、列名的照片提供者，以及公開的通報／聯絡小工具；保留機關撰寫的新聞稿文字和公家機構 |
| ev01 | real | https://tam.gov.taipei/News_Content.aspx?n=0258A8C5F361FF53&s=94A53095C24D62AB&sms=C859FAFAA10995CD | [Taiwan Open Government Data License 1.0, museum-authored text](https://tam.gov.taipei/News_Content.aspx?Create=1&n=949BF761EF9FC23D&s=2090B6F3C89E4D89&sms=958714835D96FFE0&state=F5D336F102ACBC68) | 移除外部報名表、附件 PDF 連結、圖片、瀏覽人次、維護時間戳記，以及一位列名職員的電話／電子郵件 |
| ev02 | real | https://booking.kcg.gov.tw/course/course_detail/1418.html | [Taiwan Open Government Data License 1.0, city-authored text](https://booking.kcg.gov.tw/course/proclaim.html) | 移除報名網址和身分登記說明、列名的聯絡人和電話、地址地圖小工具、社群按鈕和圖片 |
| sc02 | real | https://files.sciengine.com/pdfs/2096-2223/7370D8E284DF46F9B6761EB56C1E6C16-1790761277739.pdf | [CC BY 4.0, China Scientific Data](https://cnic.cas.cn/jgsz/kyywbm/qycxxjxxjssys/cgcc/202106/t20210628_6118574.html) | 移除：側欄註記裡通訊作者的電子郵件地址；移除：資料集資訊表裡資料通訊作者的電子郵件地址；移除：期刊標誌圖片，以及 Open Access、Creative Commons BY、CSTR 和 DOI 徽章圖片 |
| pt01 | real | https://data.epo.org/linked-data/data/publication/EP/2019535/A1/-.json | [CC BY 4.0, EPO Linked Open EP Data bibliographic facts](https://www.epo.org/en/searching-for-patents/data/linked-open-data) | 移除：發明人和代理人的個人姓名與聯絡地址 |
| pt02 | real | https://data.epo.org/linked-data/data/publication/EP/1733853/A1/-.json | [CC BY 4.0, EPO Linked Open EP Data bibliographic facts](https://www.epo.org/en/searching-for-patents/data/linked-open-data) | 移除：發明人／代理人的個人姓名和所有聯絡地址 |
| jb01 | real | https://www.usajobs.gov/job/891484300 | [US federal public domain, agency-authored announcement](https://www.govinfo.gov/content/pkg/USCODE-2024-title17/html/USCODE-2024-title17-chap1-sec105.htm) | 移除 USAJOBS 導覽、機關聯絡資訊、外部連結、福利制式說明和應徵小工具；沒有任何應徵者資料 |
| jb02 | real | https://www.usajobs.gov/job/893580500 | [US federal public domain, agency-authored announcement](https://www.govinfo.gov/content/pkg/USCODE-2024-title17/html/USCODE-2024-title17-chap1-sec105.htm) | 移除 USAJOBS 導覽、機關聯絡資訊、外部連結、福利制式說明和應徵小工具；沒有任何應徵者資料 |
| jb03 | real | https://www.ntpc.gov.tw/ch/home.jsp?dataserno=ecd3afb3783f89558502ddd35f4c0ef6&id=361671ed057b47bd | [Taiwan Open Government Data License 1.0, city-authored text](https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7) | 移除列名的聯絡職員、電話／電子郵件地址、郵寄地址和應徵網址、身分登記細節、導覽、社群按鈕和標誌 |
| jb04 | real | https://www.ntpc.gov.tw/ch/home.jsp?dataserno=aa076d144bbfd6d24643422526f90428&id=361671ed057b47bd | [Taiwan Open Government Data License 1.0, city-authored text](https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7) | 移除列名的聯絡職員、電話／電子郵件地址、外部徵才網址、導覽、社群按鈕和標誌 |
| jb05 | real | https://www.ntpc.gov.tw/ch/home.jsp?dataserno=bf024d438fa71c490257a93bf50331e9&id=361671ed057b47bd | [Taiwan Open Government Data License 1.0, city-authored text](https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7) | 移除列名的聯絡職員、電話號碼、導覽、社群按鈕、外部徵才網址和標誌；沒有任何應徵者資料 |
| jb08 | real | https://www.ntpc.gov.tw/ch/home.jsp?dataserno=54ab6c0613a86a722dd52e839d24328f&id=361671ed057b47bd | [Taiwan Open Government Data License 1.0, city-authored text](https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7) | 移除列名的聯絡職員、電話／電子郵件地址、導覽、社群按鈕、外部徵才網址和標誌；從模型輸入中移除簽名說明，但保留文件上的條件 |
| cv01 | template | https://www.eeas.europa.eu/sites/default/files/documents/2025/Europass-cv-en%20template_0.pdf | [EEAS reuse with attribution, EU-owned template](https://www.eeas.europa.eu/eeas/legal-notice_en) | 從填好的版本移除 Europass 標誌、圖示符號、照片預留位置和說明用的預留文字；沒有保留真實簽名或私人聯絡資訊；只填入虛構的 Rowan Vale 資料和一個 .example 電子郵件地址 |
| cv02 | template | https://tahatu.govt.nz/api/documents/serve/39/Work-focused-CV-template_Orn1VW9.docx | [CC BY 4.0, TEC-authored template content](https://tahatu.govt.nz/using-our-content) | 把所有電話、街道地址和推薦人的預留位置換成虛構的 .example 電子郵件和 'available on request'；沒有保留簽名或第三方圖像素材 |
| cv03 | template | https://tahatu.govt.nz/api/documents/serve/40/Skills-focused-CV-template_WVQG0yl.docx | [CC BY 4.0, TEC-authored template content](https://tahatu.govt.nz/using-our-content) | 把電話、街道地址和推薦人的預留位置換成虛構的 .example 聯絡資料；沒有保留簽名或第三方圖像素材；填寫之前已移除原本範例的聯絡資訊和範例技能 |
| cv04 | template | https://www.eso.taichung.gov.tw/media/7733/5721152420.pdf | [Taichung government website reuse declaration](https://www.eso.taichung.gov.tw/963515/post) | 身分證號、護照、照片、私人地址、電話、緊急聯絡人、家庭、兵役、身心障礙／原住民身分、房屋貸款，以及所有簽名／核准欄位都留白；填好的內容只有虛構的 Lin Yun-Tang 資料；沒有保留真實的個人聯絡資訊或第三方圖像素材 |
| cv05 | template | https://www.overleaf.com/latex/templates/traditional-chinese-resume-template-academic/zqgqgwwdngfy.pdf | [CC BY 4.0](https://www.overleaf.com/latex/templates/traditional-chinese-resume-template-academic/zqgqgwwdngfy) | 移除原本預留的電話、電子郵件和 LinkedIn 行；填入虛構的 .example 電子郵件和作品集網址；沒有保留簽名、私人聯絡資訊或第三方圖像素材 |
| re01 | real | https://www.realestatesales.gov/asset-details/?property_id=27 | [US federal public domain, GSA-authored listing text](https://www.gsa.gov/website-information/website-policies) | 移除刊登經紀人的姓名、電話／電子郵件、競標／看屋／出價表單小工具、照片／影片、外部文件連結、導覽和標誌 |
| re02 | real | https://www.realestatesales.gov/asset-details/?property_id=53 | [US federal public domain, GSA-authored listing text](https://www.gsa.gov/website-information/website-policies) | 移除刊登經紀人的姓名、電話／電子郵件、競標／看屋／出價表單小工具、照片／影片、外部文件連結、導覽和標誌 |
| re03 | real | https://esvc.fnp.gov.tw/openDataSource?area=all&format=json&source=CftPost | [Taiwan Open Government Data License 1.0](https://data.gov.tw/dataset/9655) | 從資料集回應中移除圖片網址、公告／通知附件、內部紀錄鍵值、備忘錄聯絡資訊和其他紀錄；只保留選取的那一筆標的 |
| sc04 | real | https://arxiv.org/pdf/2503.03163 | [CC BY 4.0 (arXiv record license field)](https://oaipmh.arxiv.org/oai?verb=GetRecord&identifier=oai:arXiv.org:2503.03163&metadataPrefix=arXiv) | - |

## <a id="notices"></a>聲明

授權要求註明出處的文件（CC BY、CC BY-SA、各政府開放授權、各再利用聲明），都透過來源連結註明發布者或作者，並在上表列出修改。

本 benchmark 包含依 Open Government Licence v3.0（<https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/>）授權的公部門資訊（Contains public sector information licensed under the Open Government Licence v3.0）：LEA-EN-03、PRO-EN-01、PRO-EN-02、PRO-EN-03、PRO-EN-04、PRO-EN-05、PRO-EN-06、HR-EN-01、rg01、mt01。

本 benchmark 包含依 Open Government Licence - Canada（<https://open.canada.ca/en/open-government-licence-canada>）授權的資訊（Contains information licensed under the Open Government Licence - Canada）：REG-EN-01。

各來源的台灣政府機關提供的開放資料，依 Open Government Data License, version 1.0（政府資料開放授權條款第 1 版，<https://data.gov.tw/license>）釋出：RCT-zh-TW-03、STMT-zh-TW-01、EXP-zh-TW-01、PAY-zh-TW-02、PAY-zh-TW-03、AGR-TW-01、AGR-TW-02、AGR-TW-03、LEA-TW-01、LEA-TW-02、LEA-TW-03、GOV-TW-01、GOV-TW-05、GOV-TW-03、GOV-TW-04、REG-TW-01、MED-TW-02、MED-TW-03、FIN-TW-01、FIN-TW-04、HR-TW-01、HR-TW-02、pr05、pr06、pr07、pr08、nw02、nw03、ev01、ev02、jb03、jb04、jb05、jb08、re03。

- RCT-zh-TW-01 是 Solomon203 在 Wikimedia Commons 上的照片，經過上表列出的修改，以相同授權（CC BY-SA 3.0）分享。
- RCT-zh-TW-02 是 Solomon203 在 Wikimedia Commons 上的照片，經過上表列出的修改，以相同授權（CC BY-SA 4.0）分享。
- pr04 取自 Seeed Studio wiki，經過上表列出的修改，以相同授權（CC BY-SA 3.0，Seeed 文件）分享。
- pr09 取自 Seeed Studio wiki，經過上表列出的修改，以相同授權（CC BY-SA 3.0，Seeed 文件）分享。

### MIT

這些文件是填好的 HTML 範本，範本以 MIT 授權釋出：

- INV-en-04: Copyright (c) 2026 Anvil Foundry Inc.
- INV-en-05: Copyright (c) 2021 Sparksuite
- INV-en-07: Copyright (c) 2026 PeterMue
- RCT-en-02, RCT-en-03, RCT-en-04, RCT-en-05: Copyright (c) 2026 ReceiptNumber
- PO-en-04: Copyright (c) 2026 fatiboams

```
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
