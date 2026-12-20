-- V3: campos extraídos do documento pelo motor (CNPJ, número da nota, valor total, datas). Aditiva.
ALTER TABLE document ADD COLUMN extracted_fields VARCHAR(2000);
