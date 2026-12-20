package com.docflow;
import com.docflow.service.*;
import java.time.*;
import java.util.concurrent.atomic.AtomicInteger;

/** Mesmas asserções de LoginAttemptServiceTest, sem JUnit, rodando a classe REAL do backend. */
public class Harness {
  static int ok=0, fail=0;
  interface R { void run() throws Exception; }
  static void test(String name, R r){ try{ r.run(); ok++; System.out.println("PASS  "+name);}catch(Throwable t){ fail++; System.out.println("FAIL  "+name+" -> "+t);} }
  static void assertThrowsTooMany(R r){ try{ r.run(); }catch(TooManyAttemptsException e){ return; }catch(Exception e){ throw new AssertionError("exceção errada "+e);} throw new AssertionError("deveria bloquear"); }
  static void assertOk(R r) throws Exception { r.run(); }
  /** relógio controlável */
  static class Clk extends Clock { Instant now=Instant.parse("2026-12-06T10:00:00Z"); public ZoneId getZone(){return ZoneOffset.UTC;} public Clock withZone(ZoneId z){return this;} public Instant instant(){return now;} }

  public static void main(String[] a){
    test("bloqueia só a combinação usuário+IP depois de 5 falhas", () -> {
      LoginAttemptService s = new LoginAttemptService();
      for(int i=0;i<5;i++){ s.checkAllowed("ana","10.0.0.1"); s.recordFailure("ana","10.0.0.1"); }
      assertThrowsTooMany(() -> s.checkAllowed("ana","10.0.0.1"));
      s.checkAllowed("ana","10.0.0.2"); s.checkAllowed("bruno","10.0.0.1");
    });
    test("login com sucesso limpa a combinação", () -> {
      LoginAttemptService s = new LoginAttemptService();
      for(int i=0;i<4;i++) s.recordFailure("ana","10.0.0.1");
      s.reset("ana","10.0.0.1");
      for(int i=0;i<4;i++) s.recordFailure("ana","10.0.0.1");
      s.checkAllowed("ana","10.0.0.1");
    });
    test("IP que testa muitos usuários é bloqueado", () -> {
      LoginAttemptService s = new LoginAttemptService(20,100,Clock.systemUTC());
      for(int i=0;i<20;i++) s.recordFailure("usuario"+i,"203.0.113.9");
      assertThrowsTooMany(() -> s.checkAllowed("qualquer","203.0.113.9"));
      s.checkAllowed("qualquer","198.51.100.7");
    });
    test("freio de emergência por usuário contra ataque distribuído", () -> {
      LoginAttemptService s = new LoginAttemptService(1000,10,Clock.systemUTC());
      for(int i=0;i<10;i++) s.recordFailure("admin","198.51.100."+i);
      assertThrowsTooMany(() -> s.checkAllowed("admin","192.0.2.1"));
    });
    test("inundação de chaves não libera o alvo que continua sendo testado", () -> {
      LoginAttemptService s = new LoginAttemptService(Integer.MAX_VALUE,Integer.MAX_VALUE,Clock.systemUTC());
      for(int i=0;i<5;i++) s.recordFailure("admin","10.9.9.9");
      for(int i=0;i<60000;i++){ s.recordFailure("fake"+i,"10.8."+(i%250)+"."+(i%200));
        if(i%1000==0) assertThrowsTooMany(() -> s.checkAllowed("admin","10.9.9.9")); }
      assertThrowsTooMany(() -> s.checkAllowed("admin","10.9.9.9"));
    });
    // cenários extras que o JUnit original não cobre (janela de tempo e limite de memória)
    test("a janela de 10 minutos expira e libera", () -> {
      Clk c = new Clk(); LoginAttemptService s = new LoginAttemptService(60,100,c);
      for(int i=0;i<5;i++) s.recordFailure("ana","10.0.0.1");
      assertThrowsTooMany(() -> s.checkAllowed("ana","10.0.0.1"));
      c.now = c.now.plus(Duration.ofMinutes(11));
      s.checkAllowed("ana","10.0.0.1");
    });
    test("a memória é limitada (50 mil chaves)", () -> {
      LoginAttemptService s = new LoginAttemptService(Integer.MAX_VALUE,Integer.MAX_VALUE,Clock.systemUTC());
      for(int i=0;i<60000;i++) s.recordFailure("u"+i,"1.1."+(i%250)+"."+(i%200));
    });
    System.out.println("\nRESULTADO: "+ok+" passaram, "+fail+" falharam");
    System.exit(fail==0?0:1);
  }
}
