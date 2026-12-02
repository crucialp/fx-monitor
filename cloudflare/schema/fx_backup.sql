-- Yahoo 1분 시세가 끊길 때 메울 예비 시세: Wise 시장 중간 환율을 1분마다 기록(backup-worker), 5일 보관
CREATE TABLE IF NOT EXISTS fx_backup (
  cur TEXT NOT NULL,      -- USD / JPY / EUR (대 원화, JPY 는 1엔당)
  m   INTEGER NOT NULL,   -- 기록 시각(epoch 분)
  v   REAL NOT NULL,
  PRIMARY KEY (cur, m)
);
CREATE INDEX IF NOT EXISTS fx_backup_m ON fx_backup (m);   -- 매시 오래된 기록 지울 때 표 전체를 훑지 않게(2026-12-02 D1 읽기 한도 초과)
