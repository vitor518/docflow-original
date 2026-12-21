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
 * Fluxo completo contra H2 em memória: login, motor enviando documentos, filtros, categorias restritas
 * (LGPD), reclassificação e configuração. Rode com: mvn verify
 */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class ApiIntegrationTest {

    @Autowired
    MockMvc mvc;
    @Autowired
    ObjectMapper json;

    private static final String AGENT = "X-Agent-Key";
    private static final String AGENT_KEY = "test-agent-key";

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

    private JsonNode ingest(String category, String name) throws Exception {
        String payload = """
                {"eventId":"%s","originalName":"scan.pdf","fileName":"%s","relativePath":"Arquivo_Digital/%s/%s",
                 "category":"%s","status":"PROCESSED","sha256":"abc","sizeBytes":2048,"pageCount":1,"ocrUsed":false,
                 "confidence":0.9,"matchedKeywords":"X","textExcerpt":"conteudo %s","needsReview":false,"note":""}
                """.formatted(UUID.randomUUID(), name, category, name, category, name);
        MvcResult r = mvc.perform(post("/api/agent/documents").header(AGENT, AGENT_KEY)
                .contentType(MediaType.APPLICATION_JSON).content(payload))
                .andExpect(status().isCreated()).andReturn();
        return body(r);
    }

    // ── testes ────────────────────────────────────────────────────────────────
    @Test
    void loginErradoRetorna401ESemTokenRetorna401() throws Exception {
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                .content("{\"username\":\"admin\",\"password\":\"errada\"}")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/documents")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/documents").header("Authorization", "Bearer invalido")).andExpect(status().isUnauthorized());
    }

    @Test
    void agenteExigeChaveETokenDeUsuarioNaoServeParaAgente() throws Exception {
        mvc.perform(get("/api/agent/config")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/agent/config").header(AGENT, "errada")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/agent/config").header("Authorization", admin())).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/agent/config").header(AGENT, AGENT_KEY)).andExpect(status().isOk());
    }

    @Test
    void chaveDoAgenteNaoDaAcessoAEndpointsDeUsuario() throws Exception {
        mvc.perform(get("/api/documents").header(AGENT, AGENT_KEY)).andExpect(status().isUnauthorized());
    }

    @Test
    void ingestEIdempotentePorEventId() throws Exception {
        String payload = """
                {"eventId":"evt-fixo-1","originalName":"a.pdf","fileName":"a.pdf","relativePath":"x/a.pdf",
                 "category":"FISCAL","status":"PROCESSED","sizeBytes":10,"pageCount":1,"ocrUsed":false,
                 "confidence":1.0,"needsReview":false}
                """;
        long first = body(mvc.perform(post("/api/agent/documents").header(AGENT, AGENT_KEY)
                .contentType(MediaType.APPLICATION_JSON).content(payload)).andExpect(status().isCreated()).andReturn())
                .get("id").asLong();
        long second = body(mvc.perform(post("/api/agent/documents").header(AGENT, AGENT_KEY)
                .contentType(MediaType.APPLICATION_JSON).content(payload)).andExpect(status().isCreated()).andReturn())
                .get("id").asLong();
        assertEquals(first, second);
    }

    @Test
    void categoriaDesconhecidaCaiEmGeral() throws Exception {
        JsonNode created = ingest("NAO_EXISTE", "x.pdf");
        MvcResult r = mvc.perform(get("/api/documents/" + created.get("id").asLong()).header("Authorization", admin()))
                .andExpect(status().isOk()).andReturn();
        assertEquals("GERAL", body(r).get("categoryName").asText());
    }

    @Test
    void buscaPorTextoEFiltroDeStatus() throws Exception {
        String unique = "buscavel" + UUID.randomUUID().toString().substring(0, 8);
        ingest("FISCAL", unique + ".pdf");
        MvcResult r = mvc.perform(get("/api/documents").param("q", unique).header("Authorization", admin()))
                .andExpect(status().isOk()).andReturn();
        assertEquals(1, body(r).get("totalElements").asInt());

        MvcResult none = mvc.perform(get("/api/documents").param("q", unique).param("status", "QUARANTINE")
                .header("Authorization", admin())).andExpect(status().isOk()).andReturn();
        assertEquals(0, body(none).get("totalElements").asInt());
    }

    @Test
    void viewerNaoVeCategoriaRestrita() throws Exception {
        String admin = admin();
        String login = "viewer" + UUID.randomUUID().toString().substring(0, 6);
        mvc.perform(post("/api/users").header("Authorization", admin).contentType(MediaType.APPLICATION_JSON)
                .content("{\"username\":\"" + login + "\",\"fullName\":\"Leitor\",\"password\":\"senha-forte-1\",\"role\":\"VIEWER\"}"))
                .andExpect(status().isCreated());
        String viewer = login(login, "senha-forte-1");

        JsonNode rh = ingest("RH", "holerite.pdf");
        long rhId = rh.get("id").asLong();

        mvc.perform(get("/api/documents/" + rhId).header("Authorization", admin)).andExpect(status().isOk());
        mvc.perform(get("/api/documents/" + rhId).header("Authorization", viewer)).andExpect(status().isForbidden());
        mvc.perform(get("/api/documents/" + rhId + "/file").header("Authorization", viewer))
                .andExpect(status().isForbidden());

        MvcResult list = mvc.perform(get("/api/documents").param("size", "100").header("Authorization", viewer))
                .andExpect(status().isOk()).andReturn();
        for (JsonNode d : body(list).get("content")) {
            assertNotEquals("RH", d.get("categoryName").asText());
        }
        // e o viewer não pode alterar nada
        mvc.perform(patch("/api/documents/" + rhId + "/category").header("Authorization", viewer)
                .contentType(MediaType.APPLICATION_JSON).content("{\"categoryId\":1}")).andExpect(status().isForbidden());
        mvc.perform(get("/api/users").header("Authorization", viewer)).andExpect(status().isForbidden());
    }

    @Test
    void reclassificarLimpaRevisaoERegistraQuem() throws Exception {
        String admin = admin();
        long id = ingest("NAO_EXISTE", "revisar.pdf").get("id").asLong();
        JsonNode fiscal = null;
        for (JsonNode c : body(mvc.perform(get("/api/categories").header("Authorization", admin)).andReturn())) {
            if ("FISCAL".equals(c.get("name").asText())) {
                fiscal = c;
            }
        }
        assertNotNull(fiscal);
        MvcResult r = mvc.perform(patch("/api/documents/" + id + "/category").header("Authorization", admin)
                .contentType(MediaType.APPLICATION_JSON).content("{\"categoryId\":" + fiscal.get("id").asLong() + "}"))
                .andExpect(status().isOk()).andReturn();
        assertEquals("FISCAL", body(r).get("categoryName").asText());
        assertEquals("admin", body(r).get("reclassifiedBy").asText());
        assertFalse(body(r).get("needsReview").asBoolean());
    }

    @Test
    void alterarCategoriaAumentaAVersaoDaConfiguracaoDoMotor() throws Exception {
        int before = body(mvc.perform(get("/api/agent/config").header(AGENT, AGENT_KEY)).andReturn()).get("version").asInt();
        mvc.perform(post("/api/categories").header("Authorization", admin()).contentType(MediaType.APPLICATION_JSON)
                .content("{\"name\":\"juridico" + System.nanoTime() % 10000 + "\",\"color\":\"#112233\",\"priority\":60,"
                        + "\"restricted\":false,\"keywords\":[\"contrato social\",\"  \",\"CONTRATO SOCIAL\"]}"))
                .andExpect(status().isCreated());
        JsonNode after = body(mvc.perform(get("/api/agent/config").header(AGENT, AGENT_KEY)).andReturn());
        assertTrue(after.get("version").asInt() > before);
        boolean found = false;
        for (JsonNode c : after.get("categories")) {
            if (c.get("name").asText().startsWith("JURIDICO")) {
                found = true;
                assertEquals(1, c.get("keywords").size()); // vazio e repetido foram descartados
            }
        }
        assertTrue(found);
    }

    @Test
    void categoriaGeralNaoPodeSerRemovida() throws Exception {
        String admin = admin();
        long geralId = -1;
        for (JsonNode c : body(mvc.perform(get("/api/categories").header("Authorization", admin)).andReturn())) {
            if ("GERAL".equals(c.get("name").asText())) {
                geralId = c.get("id").asLong();
            }
        }
        mvc.perform(delete("/api/categories/" + geralId).header("Authorization", admin)).andExpect(status().isBadRequest());
    }

    @Test
    void heartbeatEntregaComandosDoPainelUmaVez() throws Exception {
        mvc.perform(post("/api/engine/commands").header("Authorization", admin()).contentType(MediaType.APPLICATION_JSON)
                .content("{\"type\":\"RELOAD_CONFIG\"}")).andExpect(status().isAccepted());
        mvc.perform(post("/api/engine/commands").header("Authorization", admin()).contentType(MediaType.APPLICATION_JSON)
                .content("{\"type\":\"FORMAT_C\"}")).andExpect(status().isBadRequest());

        String hb = "{\"version\":\"3.0.0\",\"hostname\":\"srv\",\"pendingQueue\":0,\"diskFreeGb\":100.0}";
        JsonNode first = body(mvc.perform(post("/api/agent/heartbeat").header(AGENT, AGENT_KEY)
                .contentType(MediaType.APPLICATION_JSON).content(hb)).andExpect(status().isOk()).andReturn());
        assertEquals("RELOAD_CONFIG", first.get("commands").get(0).asText());
        JsonNode second = body(mvc.perform(post("/api/agent/heartbeat").header(AGENT, AGENT_KEY)
                .contentType(MediaType.APPLICATION_JSON).content(hb)).andReturn());
        assertEquals(0, second.get("commands").size());

        MvcResult st = mvc.perform(get("/api/engine/status").header("Authorization", admin())).andReturn();
        assertTrue(body(st).get("online").asBoolean());
    }

    @Test
    void ultimoAdminAtivoNaoPodeSerDesativado() throws Exception {
        String admin = admin();
        long adminId = body(mvc.perform(get("/api/auth/me").header("Authorization", admin)).andReturn()).get("id").asLong();
        mvc.perform(put("/api/users/" + adminId).header("Authorization", admin).contentType(MediaType.APPLICATION_JSON)
                .content("{\"fullName\":\"Administrador\",\"role\":\"ADMIN\",\"active\":false}"))
                .andExpect(status().isConflict());
    }

    @Test
    void validacaoRetorna400ComCampos() throws Exception {
        MvcResult r = mvc.perform(post("/api/categories").header("Authorization", admin())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"name\":\"nome invalido!\",\"priority\":0,\"restricted\":false}"))
                .andExpect(status().isBadRequest()).andReturn();
        assertTrue(body(r).get("fields").has("name"));
    }

    @Test
    void dashboardResponde() throws Exception {
        String admin = admin();
        mvc.perform(get("/api/dashboard/summary").header("Authorization", admin)).andExpect(status().isOk());
        MvcResult t = mvc.perform(get("/api/dashboard/timeline").param("days", "7").header("Authorization", admin))
                .andExpect(status().isOk()).andReturn();
        assertEquals(7, body(t).size());
        mvc.perform(get("/api/dashboard/by-category").header("Authorization", admin)).andExpect(status().isOk());
    }
}
