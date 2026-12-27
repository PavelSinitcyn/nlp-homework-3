"""Install pinned multilingual encoders and a larger local instruction model."""
from setup_models import fetch, ROOT

FILES = {
    'instruct.gguf': ('Qwen/Qwen2.5-1.5B-Instruct-GGUF', '91cad51170dc346986eccefdc2dd33a9da36ead9', 'qwen2.5-1.5b-instruct-q4_k_m.gguf', '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e'),
}
for key, repo, revision, weights, tokenizer in [
    ('dense','sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2','e8f8c211226b894fcb81acc59f3b34ba3efd5f42','98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f','2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8'),
    ('cross','cross-encoder/mmarco-mMiniLMv2-L12-H384-v1','1427fd652930e4ba29e8149678df786c240d8825','6c2513767fb63d008a4377bef7a7a3555433d9436342bb53e35a3a72ffc52d4b','62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626'),
]:
    FILES[key+'.onnx']=(repo, revision, 'onnx/model_quint8_avx2.onnx', weights)
    FILES[key+'.json']=(repo, revision, 'tokenizer.json', tokenizer)

if __name__=='__main__':
    folder=ROOT/'models'
    folder.mkdir(exist_ok=True)
    for name,(repo,rev,path,sha) in FILES.items():
        fetch(f'https://huggingface.co/{repo}/resolve/{rev}/{path}',folder/name,sha)
