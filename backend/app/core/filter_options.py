"""筛选选项配置 - 定义所有筛选维度的选项及联动关系"""

from app.models.schemas import CountryFilterConfig, EraOption, FilterOptions, FormOption

# ─── 国家/地区筛选配置 ─────────────────────────────────────────────

FILTER_OPTIONS = FilterOptions(
    countries=[
        {"value": "中国", "label": "中国"},
        {"value": "美国", "label": "美国"},
        {"value": "英国", "label": "英国"},
        {"value": "法国", "label": "法国"},
        {"value": "日本", "label": "日本"},
        {"value": "德国", "label": "德国"},
    ],
    country_configs=[
        CountryFilterConfig(
            country="中国",
            label="中国",
            eras=[
                EraOption(value="先秦", label="先秦"),
                EraOption(value="汉", label="汉"),
                EraOption(value="魏晋南北朝", label="魏晋南北朝"),
                EraOption(value="唐", label="唐"),
                EraOption(value="宋", label="宋"),
                EraOption(value="元", label="元"),
                EraOption(value="明", label="明"),
                EraOption(value="清", label="清"),
                EraOption(value="现当代", label="现当代"),
            ],
            forms=[
                FormOption(
                    value="诗",
                    label="诗",
                    subcategories=["五言绝句", "七言绝句", "五言律诗", "七言律诗", "古体诗"],
                ),
                FormOption(value="词", label="词", subcategories=[]),
                FormOption(value="曲", label="曲", subcategories=[]),
                FormOption(value="赋", label="赋", subcategories=[]),
                FormOption(value="现代诗", label="现代诗", subcategories=[]),
            ],
        ),
        CountryFilterConfig(
            country="美国",
            label="美国",
            eras=[
                EraOption(value="浪漫主义", label="浪漫主义"),
                EraOption(value="现代", label="现代"),
                EraOption(value="当代", label="当代"),
            ],
            forms=[
                FormOption(value="Sonnet", label="十四行诗"),
                FormOption(value="Free Verse", label="自由诗"),
                FormOption(value="Ode", label="颂歌"),
                FormOption(value="Ballad", label="叙事诗"),
            ],
        ),
        CountryFilterConfig(
            country="英国",
            label="英国",
            eras=[
                EraOption(value="中世纪", label="中世纪"),
                EraOption(value="文艺复兴", label="文艺复兴"),
                EraOption(value="浪漫主义", label="浪漫主义"),
                EraOption(value="维多利亚", label="维多利亚时代"),
                EraOption(value="现代", label="现代"),
                EraOption(value="当代", label="当代"),
            ],
            forms=[
                FormOption(value="Sonnet", label="十四行诗"),
                FormOption(value="Free Verse", label="自由诗"),
                FormOption(value="Ode", label="颂歌"),
                FormOption(value="Ballad", label="叙事诗"),
                FormOption(value="Epic", label="史诗"),
            ],
        ),
        CountryFilterConfig(
            country="法国",
            label="法国",
            eras=[
                EraOption(value="古典", label="古典时期"),
                EraOption(value="浪漫主义", label="浪漫主义"),
                EraOption(value="象征主义", label="象征主义"),
                EraOption(value="现代", label="现代"),
            ],
            forms=[
                FormOption(value="Sonnet", label="十四行诗"),
                FormOption(value="Free Verse", label="自由诗"),
                FormOption(value="Alexandrin", label="亚历山大体"),
            ],
        ),
        CountryFilterConfig(
            country="日本",
            label="日本",
            eras=[
                EraOption(value="古典", label="古典"),
                EraOption(value="江户", label="江户时代"),
                EraOption(value="现代", label="现代"),
            ],
            forms=[
                FormOption(value="Haiku", label="俳句"),
                FormOption(value="Tanka", label="短歌"),
                FormOption(value="Free Verse", label="自由诗"),
            ],
        ),
        CountryFilterConfig(
            country="德国",
            label="德国",
            eras=[
                EraOption(value="古典", label="古典时期"),
                EraOption(value="浪漫主义", label="浪漫主义"),
                EraOption(value="现代", label="现代"),
            ],
            forms=[
                FormOption(value="Sonnet", label="十四行诗"),
                FormOption(value="Free Verse", label="自由诗"),
                FormOption(value="Ode", label="颂歌"),
            ],
        ),
    ],
    languages=[
        {"value": "", "label": "不限"},
        {"value": "zh", "label": "中文"},
        {"value": "en", "label": "英文"},
        {"value": "fr", "label": "法文"},
        {"value": "ja", "label": "日文"},
        {"value": "de", "label": "德文"},
    ],
    themes=[
        "山水", "爱情", "离别", "战争", "哲理", "田园",
        "边塞", "自然", "季节", "思乡", "友情",
    ],
    result_counts=[5, 10, 20],
    show_traditional_label="包含繁体诗词",
)
