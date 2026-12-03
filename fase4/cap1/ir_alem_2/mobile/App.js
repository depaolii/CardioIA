/**
 * CardioIA Mobile (Fase 4, Ir Além 2)
 *
 * App em React Native (Expo) que envia uma radiografia de tórax para o backend Flask da Parte 2
 * (rota /api/analisar) e mostra a categoria de cada CNN: Normal ou Pneumonia.
 *
 * Endereço do backend: variável EXPO_PUBLIC_API_URL ou o campo "Servidor" na tela.
 * No celular, use o IP do computador na rede Wi-Fi (ex.: http://192.168.0.10:5000).
 */
import { StatusBar } from 'expo-status-bar';
import * as ImagePicker from 'expo-image-picker';
import { useEffect, useState } from 'react';
import {
  ActivityIndicator, Image, Platform, Pressable, SafeAreaView, ScrollView, StyleSheet, Text, TextInput, View,
} from 'react-native';

// Cores num lugar só (mesmo tema escuro do protótipo web)
const COR = {
  fundo: '#0a0a0a', cartao: '#161616', borda: '#2a2a2a', texto: '#f0f0f0', apagado: '#9ca3af',
  destaque: '#3b82f6', ok: '#22c55e', alerta: '#ef4444', duvida: '#f59e0b',
};
const COR_DA_CONCLUSAO = { ok: COR.ok, alerta: COR.alerta, duvida: COR.duvida };
const API_PADRAO = process.env.EXPO_PUBLIC_API_URL || 'http://127.0.0.1:5000';

export default function App() {
  const [servidor, setServidor] = useState(API_PADRAO);
  const [exemplos, setExemplos] = useState([]);
  const [imagem, setImagem] = useState(null);       // { uri, nome, exemplo?, arquivo? }
  const [resultado, setResultado] = useState(null);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState('');

  // Busca os exemplos do conjunto de teste sempre que o endereço do servidor muda
  useEffect(() => {
    let ativo = true;
    fetch(`${servidor}/api/exemplos`)
      .then((r) => r.json())
      .then((lista) => { if (ativo) { setExemplos(lista); setErro(''); } })
      .catch(() => { if (ativo) { setExemplos([]); setErro('Não encontrei o servidor. Confira o endereço e se o Flask está rodando.'); } });
    return () => { ativo = false; };
  }, [servidor]);

  async function escolherDaGaleria() {
    const permissao = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!permissao.granted) { setErro('Sem permissão para abrir a galeria.'); return; }
    const escolha = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 1 });
    if (escolha.canceled) return;
    const foto = escolha.assets[0];
    setImagem({ uri: foto.uri, nome: foto.fileName || 'radiografia.jpg', tipo: foto.mimeType || 'image/jpeg', arquivo: foto.file });
    setResultado(null);
    setErro('');
  }

  function escolherExemplo(exemplo) {
    setImagem({ uri: exemplo.url, nome: exemplo.nome, exemplo: exemplo.nome });
    setResultado(null);
    setErro('');
  }

  async function analisar() {
    if (!imagem) return;
    const formulario = new FormData();
    if (imagem.exemplo) {
      formulario.append('exemplo', imagem.exemplo);
    } else if (Platform.OS === 'web') {
      formulario.append('imagem', imagem.arquivo, imagem.nome);        // no navegador vem um File
    } else {
      formulario.append('imagem', { uri: imagem.uri, name: imagem.nome, type: imagem.tipo });
    }
    setCarregando(true);
    setErro('');
    try {
      const resposta = await fetch(`${servidor}/api/analisar`, { method: 'POST', body: formulario });
      const dados = await resposta.json();
      if (!resposta.ok) throw new Error(dados.erro || 'Erro ao analisar.');
      setResultado(dados);
    } catch (e) {
      setResultado(null);
      setErro(e.message === 'Failed to fetch' ? 'Sem conexão com o servidor.' : e.message);
    } finally {
      setCarregando(false);
    }
  }

  return (
    <SafeAreaView style={estilos.tela}>
      <StatusBar style="light" />
      <ScrollView contentContainerStyle={estilos.conteudo}>
        <Text style={estilos.titulo}>🫀 CardioIA</Text>
        <Text style={estilos.subtitulo}>Assistente de raio-X de tórax: Normal ou Pneumonia</Text>

        <View style={estilos.cartao}>
          <Text style={estilos.rotulo}>1. Escolha a radiografia</Text>
          <Botao texto="Escolher da galeria" aoTocar={escolherDaGaleria} />
          <Text style={[estilos.pequeno, { marginTop: 12 }]}>Ou toque em um exemplo do conjunto de teste:</Text>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginTop: 8 }}>
            {exemplos.map((e) => (
              <Pressable key={e.nome} onPress={() => escolherExemplo(e)} accessibilityLabel={`Exemplo ${e.nome}`}
                style={[estilos.miniatura, imagem?.exemplo === e.nome && { borderColor: COR.destaque }]}>
                <Image source={{ uri: e.url }} style={estilos.miniaturaImagem} />
                <Text style={estilos.miniaturaTexto}>{e.nome.replace('.png', '')}</Text>
              </Pressable>
            ))}
          </ScrollView>
        </View>

        {imagem && (
          <View style={estilos.cartao}>
            <Text style={estilos.rotulo}>2. Enviar para as CNNs</Text>
            <Image source={{ uri: imagem.uri }} style={estilos.previa} />
            <Text style={estilos.pequeno}>{imagem.nome}</Text>
            <Botao texto={carregando ? 'Analisando...' : 'Analisar'} aoTocar={analisar} desativado={carregando} />
            {carregando && <ActivityIndicator color={COR.destaque} style={{ marginTop: 12 }} />}
          </View>
        )}

        {erro ? <View style={[estilos.cartao, { borderColor: COR.alerta }]}><Text style={{ color: '#fecaca' }}>{erro}</Text></View> : null}

        {resultado && <Resultado dados={resultado} />}

        <View style={estilos.cartao}>
          <Text style={estilos.pequeno}>Servidor (backend Flask)</Text>
          <TextInput value={servidor} onChangeText={setServidor} autoCapitalize="none" autoCorrect={false}
            style={estilos.campo} accessibilityLabel="Endereço do servidor" />
        </View>

        <Text style={estilos.aviso}>
          Protótipo acadêmico (FIAP) com dados públicos (PneumoniaMNIST). Não é dispositivo médico e não substitui o médico.
        </Text>
      </ScrollView>
    </SafeAreaView>
  );
}

function Botao({ texto, aoTocar, desativado }) {
  return (
    <Pressable onPress={aoTocar} disabled={desativado} accessibilityRole="button"
      style={({ pressed }) => [estilos.botao, (pressed || desativado) && { opacity: 0.7 }]}>
      <Text style={estilos.botaoTexto}>{texto}</Text>
    </Pressable>
  );
}

function Resultado({ dados }) {
  const cor = COR_DA_CONCLUSAO[dados.conclusao.tipo];
  return (
    <View style={estilos.cartao}>
      <Text style={estilos.rotulo}>3. Resultado</Text>
      <View style={[estilos.conclusao, { borderLeftColor: cor }]}>
        <Text style={[estilos.conclusaoTitulo, { color: cor }]}>{dados.conclusao.titulo}</Text>
        <Text style={estilos.texto}>{dados.conclusao.texto}</Text>
      </View>

      {dados.modelos.map((m) => <CartaoModelo key={m.nome} modelo={m} />)}

      <Text style={[estilos.pequeno, { marginTop: 12 }]}>Mapa de calor: em vermelho, onde a ResNet18 viu sinais de pneumonia</Text>
      <View style={estilos.linhaImagens}>
        <Image source={{ uri: dados.original }} style={estilos.metade} accessibilityLabel="Radiografia" />
        <Image source={{ uri: dados.mapa }} style={estilos.metade} accessibilityLabel="Mapa de calor" />
      </View>
    </View>
  );
}

function CartaoModelo({ modelo }) {
  const pneumonia = modelo.classe === 'Pneumonia';
  return (
    <View style={estilos.modelo}>
      <View style={estilos.linha}>
        <Text style={estilos.texto}>{modelo.nome}</Text>
        <Text style={[estilos.categoria, { backgroundColor: pneumonia ? COR.alerta : COR.ok }]}>{modelo.classe}</Text>
      </View>
      {/* barra = probabilidade de pneumonia; traço branco = limiar do modelo */}
      <View style={estilos.barra}>
        <View style={[estilos.barraCheia, { width: `${modelo.prob_pneumonia}%` }]} />
        <View style={[estilos.limiar, { left: `${modelo.limiar}%` }]} />
      </View>
      <Text style={estilos.pequeno}>
        Pneumonia: {modelo.prob_pneumonia}% (limiar {modelo.limiar}%) · no teste acertou {modelo.acuracia}%
      </Text>
    </View>
  );
}

const estilos = StyleSheet.create({
  tela: { flex: 1, backgroundColor: COR.fundo },
  conteudo: { padding: 16, paddingTop: 40, maxWidth: 560, width: '100%', alignSelf: 'center' },
  titulo: { color: COR.texto, fontSize: 28, fontWeight: '700' },
  subtitulo: { color: COR.apagado, marginBottom: 16 },
  cartao: { backgroundColor: COR.cartao, borderColor: COR.borda, borderWidth: 1, borderRadius: 14, padding: 16, marginBottom: 14 },
  rotulo: { color: COR.texto, fontSize: 17, fontWeight: '600', marginBottom: 10 },
  texto: { color: COR.texto, fontSize: 15 },
  pequeno: { color: COR.apagado, fontSize: 13 },
  botao: { backgroundColor: COR.destaque, borderRadius: 10, paddingVertical: 12, alignItems: 'center', marginTop: 8 },
  botaoTexto: { color: '#fff', fontWeight: '700', fontSize: 16 },
  miniatura: { borderWidth: 2, borderColor: COR.borda, borderRadius: 10, marginRight: 8, overflow: 'hidden', width: 84 },
  miniaturaImagem: { width: 80, height: 80 },
  miniaturaTexto: { color: COR.apagado, fontSize: 11, textAlign: 'center', paddingVertical: 2 },
  previa: { width: 200, height: 200, borderRadius: 10, alignSelf: 'center', marginBottom: 6 },
  conclusao: { borderLeftWidth: 6, paddingLeft: 12, marginBottom: 12 },
  conclusaoTitulo: { fontSize: 20, fontWeight: '700', marginBottom: 4 },
  modelo: { borderWidth: 1, borderColor: COR.borda, borderRadius: 10, padding: 12, marginTop: 8 },
  linha: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  categoria: { color: '#fff', fontWeight: '700', paddingHorizontal: 10, paddingVertical: 3, borderRadius: 8, overflow: 'hidden' },
  barra: { height: 10, backgroundColor: '#262626', borderRadius: 6, overflow: 'hidden', marginVertical: 8 },
  barraCheia: { height: '100%', backgroundColor: COR.alerta },
  limiar: { position: 'absolute', top: 0, bottom: 0, width: 2, backgroundColor: '#fff' },
  linhaImagens: { flexDirection: 'row', gap: 8, marginTop: 6 },
  metade: { flex: 1, aspectRatio: 1, borderRadius: 10 },
  campo: { color: COR.texto, borderColor: COR.borda, borderWidth: 1, borderRadius: 8, padding: 8, marginTop: 6 },
  aviso: { color: COR.apagado, fontSize: 12, textAlign: 'center', marginTop: 8, marginBottom: 24 },
});
