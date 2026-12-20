package com.docflow;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/**
 * Regressão da V1 (auditoria): cada teste leva o ID do achado que protege.
 * Rode com: mvn verify
 */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class V1SegurancaIntegrationTest {

    @Autowired
    MockMvc mvc;
    @Autowired
    ObjectMapper json;

    private static final String AGENT = "X-Agent-Key";
    private static final String AGENT_KEY = "test-agent-key";
    private static final String PASS = "senha-forte-1";

    // ── helpers ───────────────────────────────────────────────────────────────
    private JsonNode body(MvcResult r) throws Exception {
        return json.readTree(r.getResponse().getContentAsString());
    }

    private String login(String user, String pass) throws Exception {
        MvcResult r = mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                .content("{\"username\":\"" + user + "\",\"password\":\"" + pass + "\"}"))
                .andExpect(status().isOk()).andReturn();
        return "Bearer " + body(r).get("token").asText();
    }

    private String admin() throws Exception {
        return login("admin", "admin-pass-123");
    }

    /** Cria um usuário com o papel dado e devolve o cabeçalho Authorization dele. */
    private String userWithRole(String role) throws Exception {
        String login = role.toLowerCase().substring(0, 3) + UUID.randomUUID().toString().substring(0, 6);
        mvc.perform(post("/api/users").header("Authorization", admin()).contentType(MediaType.APPLICATION_JSON)
                .content("{\"username\":\"" + login + "\",\"fullName\":\"Teste\",\"password\":\"" + PASS
                        + "\",\"role\":\"" + role + "\"}")).andExpect(status().isCreated());
        return login(login, PASS);
    }

    private long categoryId(String name) throws Exception {
        for (JsonNode c : body(mvc.perform(get("/api/categories").header("Authorization", admin())).andReturn())) {
            if (name.equals(c.get("name").asText())) {
                return c.get("id").asLong();
            }
        }
        throw new AssertionError("categoria não encontrada: " + name);
    }

    private long ingest(String category, String status, boolean needsReview) throws Exception {
        String name = UUID.randomUUID().toString().substring(0, 8) + ".pdf";
        String payload = """
                {"eventId":"%s","originalName":"%s","fileName":"%s","relativePath":"x/%s","category":"%s",
                 "status":"%s","sha256":"h","sizeBytes":10,"pageCount":1,"ocrUsed":false,"confidence":0.9,
                 "needsReview":%s,"textExcerpt":"texto","note":""}
                """.formatted(UUID.randomUUID(), name, name, name, category, status, needsReview);
        MvcResult r = mvc.perform(post("/api/agent/documents").header(AGENT, AGENT_KEY)
                .contentType(MediaType.APPLICATION_JSON).content(payload)).andExpect(status().isCreated()).andReturn();
        return body(r).get("id").asLong();
    }

    private void assertViewerBlocked(String viewer, long id) throws Exception {
        mvc.perform(get("/api/documents/" + id).header("Authorization", viewer)).andExpect(status().isForbidden());
        mvc.perform(get("/api/documents/" + id + "/file").header("Authorization", viewer)).andExpect(status().isForbidden());
        MvcResult list = mvc.perform(get("/api/documents").param("size", "100").header("Authorization", viewer))
                .andExpect(status().isOk()).andReturn();
        for (JsonNode d : body(list).get("content")) {
            assertNotEquals(id, d.get("id").asLong(), "o Leitor não deveria listar o documento " + id);
        }
    }

    // ── F-001 ─────────────────────────────────────────────────────────────────
    @Test
    void f001_duplicataDeCategoriaRestritaNaoApareceParaLeitor() throws Exception {
        String viewer = userWithRole("VIEWER");
        assertViewerBlocked(viewer, ingest("RH", "DUPLICATE", false));
    }

    @Test
    void f001_duplicataAntigaRegistradaComoGeralTambemFicaOculta() throws Exception {
        String viewer = userWithRole("VIEWER");
        assertViewerBlocked(viewer, ingest("GERAL", "DUPLICATE", false));
    }

    @Test
    void f001_quarentenaEFalhaNuncaAparecemParaLeitor() throws Exception {
        String viewer = userWithRole("VIEWER");
        assertViewerBlocked(viewer, ingest("GERAL", "QUARANTINE", false));
        assertViewerBlocked(viewer, ingest("GERAL", "FAILED", false));
    }

    @Test
    void f001_documentoEmRevisaoSoVaiParaOLeitorDepoisDeConfirmado() throws Exception {
        String viewer = userWithRole("VIEWER");
        String operator = userWithRole("OPERATOR");
        long id = ingest("FISCAL", "PROCESSED", true);                  // classificação ainda não confirmada
        assertViewerBlocked(viewer, id);
        mvc.perform(patch("/api/documents/" + id + "/category").header("Authorization", operator)
                .contentType(MediaType.APPLICATION_JSON).content("{\"categoryId\":" + categoryId("FISCAL") + "}"))
                .andExpect(status().isOk());                            // o operador confirma (needsReview = false)
        mvc.perform(get("/api/documents/" + id).header("Authorization", viewer)).andExpect(status().isOk());
    }

    @Test
    void f001_documentoNormalNaoRestritoContinuaVisivelAoLeitor() throws Exception {
        String viewer = userWithRole("VIEWER");
        long id = ingest("FISCAL", "PROCESSED", false);
        mvc.perform(get("/api/documents/" + id).header("Authorization", viewer)).andExpect(status().isOk());
    }

    // ── F-004 ─────────────────────────────────────────────────────────────────
    @Test
    void f004_operadorNaoTiraDocumentoDeCategoriaRestritaMasAdminPode() throws Exception {
        String operator = userWithRole("OPERATOR");
        long id = ingest("RH", "PROCESSED", false);
        String fiscal = "{\"categoryId\":" + categoryId("FISCAL") + "}";
        mvc.perform(patch("/api/documents/" + id + "/category").header("Authorization", operator)
                .contentType(MediaType.APPLICATION_JSON).content(fiscal)).andExpect(status().isForbidden());
        mvc.perform(patch("/api/documents/" + id + "/category").header("Authorization", admin())
                .contentType(MediaType.APPLICATION_JSON).content(fiscal)).andExpect(status().isOk());
    }

    @Test
    void f004_categoriaRestritaComDocumentosNaoPodeSerExcluida() throws Exception {
        String admin = admin();
        String name = "RESTR" + UUID.randomUUID().toString().substring(0, 5).toUpperCase().replace("-", "");
        MvcResult created = mvc.perform(post("/api/categories").header("Authorization", admin)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"name\":\"" + name + "\",\"color\":\"#112233\",\"priority\":70,\"restricted\":true,"
                        + "\"keywords\":[\"palavra sigilosa\"]}")).andExpect(status().isCreated()).andReturn();
        long catId = body(created).get("id").asLong();
        ingest(name, "PROCESSED", false);
        mvc.perform(delete("/api/categories/" + catId).header("Authorization", admin)).andExpect(status().isConflict());
    }

    // ── F-022 ─────────────────────────────────────────────────────────────────
    @Test
    void f022_leitorNaoVeCategoriaRestritaNemPalavrasChave() throws Exception {
        String viewer = userWithRole("VIEWER");
        JsonNode cats = body(mvc.perform(get("/api/categories").header("Authorization", viewer))
                .andExpect(status().isOk()).andReturn());
        assertTrue(cats.size() > 0);
        for (JsonNode c : cats) {
            assertFalse(c.get("restricted").asBoolean());
            assertEquals(0, c.get("keywords").size());
            assertNotEquals("RH", c.get("name").asText());
        }
        // o administrador continua vendo tudo
        boolean rh = false;
        for (JsonNode c : body(mvc.perform(get("/api/categories").header("Authorization", admin())).andReturn())) {
            rh |= "RH".equals(c.get("name").asText()) && c.get("keywords").size() > 0;
        }
        assertTrue(rh);
    }

    // ── F-008 ─────────────────────────────────────────────────────────────────
    @Test
    void f008_acoesSensiveisFicamNaTrilhaESoOAdminConsulta() throws Exception {
        String admin = admin();
        String operator = userWithRole("OPERATOR");
        long id = ingest("FISCAL", "PROCESSED", true);
        mvc.perform(patch("/api/documents/" + id + "/category").header("Authorization", operator)
                .contentType(MediaType.APPLICATION_JSON).content("{\"categoryId\":" + categoryId("FISCAL") + "}"))
                .andExpect(status().isOk());
        mvc.perform(get("/api/documents/" + id).header("Authorization", operator)).andExpect(status().isOk());

        JsonNode events = body(mvc.perform(get("/api/audit").param("action", "DOCUMENTO_RECLASSIFICADO")
                .param("size", "200").header("Authorization", admin)).andExpect(status().isOk()).andReturn());
        boolean found = false;
        for (JsonNode e : events.get("content")) {
            found |= String.valueOf(id).equals(e.get("targetId").asText()) && e.get("actor").asText().startsWith("ope");
        }
        assertTrue(found, "a reclassificação deveria estar na trilha");

        mvc.perform(get("/api/audit").header("Authorization", operator)).andExpect(status().isForbidden());
        mvc.perform(get("/api/audit").header("Authorization", userWithRole("VIEWER"))).andExpect(status().isForbidden());
        mvc.perform(get("/api/audit")).andExpect(status().isUnauthorized());
    }

    @Test
    void f008_loginFalhoEBloqueioFicamRegistrados() throws Exception {
        String user = "alvo" + UUID.randomUUID().toString().substring(0, 6);
        for (int i = 0; i < 6; i++) {
            mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"username\":\"" + user + "\",\"password\":\"errada-" + i + "\"}"))
                    .andExpect(status().is(i < 5 ? 401 : 429));
        }
        JsonNode failed = body(mvc.perform(get("/api/audit").param("actor", user).param("size", "50")
                .header("Authorization", admin())).andReturn()).get("content");
        assertTrue(failed.size() >= 6, "5 falhas + 1 bloqueio deveriam estar registrados");
    }

    // ── F-005 ─────────────────────────────────────────────────────────────────
    @Test
    void f005_errosDeOutroIpNaoBloqueiamODonoDaConta() throws Exception {
        String login = "dono" + UUID.randomUUID().toString().substring(0, 6);
        mvc.perform(post("/api/users").header("Authorization", admin()).contentType(MediaType.APPLICATION_JSON)
                .content("{\"username\":\"" + login + "\",\"fullName\":\"Dono\",\"password\":\"" + PASS
                        + "\",\"role\":\"VIEWER\"}")).andExpect(status().isCreated());
        for (int i = 0; i < 6; i++) {   // um desconhecido, de outro IP, erra a senha várias vezes
            mvc.perform(post("/api/auth/login").with(request -> {
                request.setRemoteAddr("203.0.113.50");
                return request;
            }).contentType(MediaType.APPLICATION_JSON)
                    .content("{\"username\":\"" + login + "\",\"password\":\"x" + i + "\"}"));
        }
        // o dono (outro IP) entra normalmente
        mvc.perform(post("/api/auth/login").with(request -> {
            request.setRemoteAddr("198.51.100.20");
            return request;
        }).contentType(MediaType.APPLICATION_JSON)
                .content("{\"username\":\"" + login + "\",\"password\":\"" + PASS + "\"}")).andExpect(status().isOk());
    }

    // ── F-010 (lado do painel): o motor informa fila morta e chave errada ─────
    @Test
    void f010_heartbeatComMensagensMortasGeraAlerta() throws Exception {
        mvc.perform(post("/api/agent/heartbeat").header(AGENT, AGENT_KEY).contentType(MediaType.APPLICATION_JSON)
                .content("{\"version\":\"3.2.0\",\"hostname\":\"srv\",\"pendingQueue\":0,\"diskFreeGb\":50.0,"
                        + "\"deadLetters\":3,\"authFailing\":false}")).andExpect(status().isOk());
        boolean alerted = false;
        for (JsonNode a : body(mvc.perform(get("/api/alerts").header("Authorization", admin())).andReturn())) {
            alerted |= a.get("message").asText().contains("rejeitadas ou desistidas");
        }
        assertTrue(alerted);
        // motores antigos (sem os campos novos) continuam funcionando
        mvc.perform(post("/api/agent/heartbeat").header(AGENT, AGENT_KEY).contentType(MediaType.APPLICATION_JSON)
                .content("{\"version\":\"3.1.0\",\"hostname\":\"srv\",\"pendingQueue\":0}")).andExpect(status().isOk());
    }

    // ── F-016 ─────────────────────────────────────────────────────────────────
    @Test
    void f016_pastaComPontoPontoEhRecusadaNasConfiguracoes() throws Exception {
        String admin = admin();
        JsonNode current = body(mvc.perform(get("/api/settings").header("Authorization", admin)).andReturn());
        ((com.fasterxml.jackson.databind.node.ObjectNode) current).put("storageDir", "../../etc");
        mvc.perform(put("/api/settings").header("Authorization", admin).contentType(MediaType.APPLICATION_JSON)
                .content(current.toString())).andExpect(status().isBadRequest());
        ((com.fasterxml.jackson.databind.node.ObjectNode) current).put("storageDir", "Arquivo_Digital");
        mvc.perform(put("/api/settings").header("Authorization", admin).contentType(MediaType.APPLICATION_JSON)
                .content(current.toString())).andExpect(status().isOk());
    }
}
