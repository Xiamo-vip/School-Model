# 资源记录 · V20

校园与程序化植被源码保留仓库原有的 [MIT 许可](LICENSE)。下表列出 V20 植被与光照所用的外部素材。素材来自 [Poly Haven](https://polyhaven.com/license)，其 CC0 授权不改变其他项目文件的授权。详见 [采集与校验清单](Reports/SourceMaps.json)。

## 图集与环境

|原始资产|来源 · 像素 · 文件数|作者|在 V20 中的用途|
|---|---|---|---|
|[Tree Bark 03](https://polyhaven.com/a/tree_bark_03)|V20 采集 · 2048×2048 · 4|Rob Tuytel|阔叶及针叶树共用树皮。由高度梯度增强微法线，取八个方向的邻域遮蔽修正 AO。|
|[Sakura Bark](https://polyhaven.com/a/sakura_bark)|V20 采集 · 1024×1024 · 3|Charlotte Baglioni|四种樱花和紫薇共享的树皮，调低亮度；紫薇为近似用材。|
|[Island Tree 02](https://polyhaven.com/a/island_tree_02)|V20 采集 · 2048×2048 · 4|Rob Tuytel、Rico Cilliers|从叶片遮罩分离单叶，重排成枝簇；柳叶等经过长宽重塑。|
|[Jacaranda Tree](https://polyhaven.com/a/jacaranda_tree)|项目已有 · 2048×2048 · 4|Rob Tuytel、Rico Cilliers|采样复叶和叶脉，用于蓝花楹与凤凰木。只取叶片，不取树干或整树。|
|[Pine Tree 01](https://polyhaven.com/a/pine_tree_01)|V20 采集 · 2048×2048 · 4|Rob Tuytel、Rico Cilliers|分离带针叶的小枝，重排为黑松和水杉的不同色簇。|
|[Palm Tree Bark](https://polyhaven.com/a/palm_tree_bark)|V20 采集 · 1024×2048 · 3|Dimitrios Savva、Rico Cilliers|同一份矩形树皮分别调成蒲葵的暖褐和大王椰子的冷灰，合并为双栏图集。|
|[Grass Ground](https://polyhaven.com/zh/a/grass_ground)|V20 采集 · 2048×2048 · 3|Charlotte Baglioni|地表草皮。调整干湿色斑、粗糙度和细节法线，承接三维草叶。|
|[Grass Bermuda 01](https://polyhaven.com/a/grass_bermuda_01)|项目已有 · 2048×2048 · 4|Rico Cilliers|狗牙根草叶、穗及青枯变化。|
|[Grass Medium 01](https://polyhaven.com/a/grass_medium_01)|项目已有 · 2048×2048 · 4|Rob Tuytel、Rico Cilliers|草叶纹理变化，与狗牙根共用弯曲草叶几何。|
|[Fern 02](https://polyhaven.com/a/fern_02)|项目已有 · 2048×2048 · 4|Rob Tuytel、Rico Cilliers|沿羽片长轴采样，供两种林下蕨类原型使用。|
|[Flower Gazania](https://polyhaven.com/a/flower_gazania)|项目已有 · 2048×2048 · 4|James Ray Cock、Jenelle van Heerden|橙黄色舌状花、花盘、带裂叶和茎部纹理。|
|[Flower Heliophila](https://polyhaven.com/a/flower_heliophila)|V20 采集 · 1024×1024 · 4|Jenelle van Heerden|浅色花瓣组织，重排成雏菊和白车轴草等小花。|
|[Dandelion 01](https://polyhaven.com/a/dandelion_01)|V20 采集 · 1024×1024 · 4|Rob Tuytel、Rico Cilliers|蒲公英裂叶、黄色花盘及花瓣组织。|
|[Periwinkle Plant](https://polyhaven.com/a/periwinkle_plant)|项目已有 · 2048×2048 · 4|Amal Kumar|叶肉及花瓣纹理跨库复用，分别改作小花和带斑纹的杜鹃花喉。|
|[Shrub 03](https://polyhaven.com/a/shrub_03)|项目已有 · 2048×2048 · 4|Rico Cilliers|追踪叶缘，按叶中脉重映射成小叶。|
|[Shrub 04](https://polyhaven.com/a/shrub_04)|V20 采集 · 2048×2048 · 4|Rico Cilliers|补充不同叶面纹理，用于灌木和修剪绿篱。|
|[Searsia Lucida](https://polyhaven.com/a/searsia_lucida)|项目已有 · 2048×2048 · 4|James Ray Cock、Jenelle van Heerden|取树皮区域制作枝干；原始遮罩与套图一并核验，不作透明枝干。|
|[Kloofendal 38d Partly Cloudy (Pure Sky)](https://polyhaven.com/a/kloofendal_38d_partly_cloudy_puresky)|项目已有 · 4096×2048 · 1|Greg Zaal、Jarod Guest|用于环境光与天空。日景另设一个太阳光源；晚景使用物理天空叠加微弱云光。|

## 实时预览

独立样区及树木查看器内的 three.js r180 随附 [原始许可](Game/Viewer/Three.LICENSE.txt)。
