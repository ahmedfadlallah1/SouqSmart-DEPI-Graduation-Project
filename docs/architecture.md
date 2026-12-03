# SouqSmart architecture

Exports: [HTML view](architecture.html) · [SVG image](architecture.svg) · [PNG image](architecture.png)

```drawio
<mxfile>
  <diagram id="aGM3tAToMzqgAxscQ0Z-" name="Page-1">
    <mxGraphModel dx="1018" dy="963" grid="1" gridSize="10" guides="1" tooltips="0" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="850" pageHeight="1100" math="0" shadow="0">
      <root>
        <mxCell id="LRxd4neYuS63YanCZEAL-0" />
        <mxCell id="LRxd4neYuS63YanCZEAL-1" parent="LRxd4neYuS63YanCZEAL-0" />
        <UserObject label="" mermaidData="{&#xa;  &quot;data&quot;: &quot;flowchart LR\r\n    Shopper([Shopper]) --&gt; CatalogUI\r\n    Shopper --&gt; ChatUI\r\n    Admin([Admin]) --&gt; DashboardUI\r\n    APIClient([API client]) --&gt; RecommendRoute\r\n\r\n    subgraph Browser[\&quot;React frontend\&quot;]\r\n        CatalogUI[\&quot;Product catalog\&quot;]\r\n        ChatUI[\&quot;Shopping chat\&quot;]\r\n        DashboardUI[\&quot;Admin dashboard\&quot;]\r\n    end\r\n\r\n    subgraph API[\&quot;FastAPI API\&quot;]\r\n        ProductsRoute[\&quot;GET /api/v1/products\&quot;]\r\n        ChatRoute[\&quot;POST /api/v1/chat\&quot;]\r\n        AnalyticsRoute[\&quot;GET /api/v1/analytics&lt;br/&gt;admin password required\&quot;]\r\n        RecommendRoute[\&quot;POST /api/v1/recommend&lt;br/&gt;structured recommendation\&quot;]\r\n    end\r\n\r\n    CatalogUI --&gt;|browse products| ProductsRoute\r\n    ProductsRoute --&gt;|catalog results| CatalogUI\r\n    RecommendRoute --&gt; DirectRecommend[\&quot;Filter, rank and compare&lt;br/&gt;without chat generation\&quot;]\r\n    DirectRecommend --&gt;|recommendation result| APIClient\r\n\r\n    ChatUI --&gt;|message + session ID| ChatRoute\r\n    ChatRoute --&gt; CacheCheck{\&quot;First message?\&quot;}\r\n    CacheCheck --&gt;|yes| RedisRead[\&quot;Read cached answer\&quot;]\r\n    CacheCheck --&gt;|no| Understand\r\n    RedisRead --&gt;|GET| Redis[(\&quot;Optional Redis cache\&quot;)]\r\n    Redis --&gt; CacheHit{\&quot;Cached answer?\&quot;}\r\n    CacheHit --&gt;|yes| SaveCachedTurn[\&quot;Save cached conversation turn\&quot;]\r\n    CacheHit --&gt;|no or Redis unavailable| Understand\r\n\r\n    subgraph Agent[\&quot;LangGraph chat workflow\&quot;]\r\n        Understand[\&quot;Understand intent and preferences&lt;br/&gt;Groq LLM\&quot;]\r\n        Intent{\&quot;Intent\&quot;}\r\n        Understand --&gt; Intent\r\n        Intent --&gt;|recommend| Recommend[\&quot;Search, filter, score and rank&lt;br/&gt;products\&quot;]\r\n        Intent --&gt;|compare| Compare[\&quot;Find named products and compare&lt;br/&gt;same-category check\&quot;]\r\n        Intent --&gt;|other| DirectReply[\&quot;Use direct reply from understanding\&quot;]\r\n        Recommend --&gt; Answer[\&quot;Write answer&lt;br/&gt;Groq LLM; validate prices or use fallback\&quot;]\r\n        Compare --&gt; Answer\r\n    end\r\n\r\n    SessionMemory[(\&quot;Conversation history and preferences&lt;br/&gt;in server RAM\&quot;)]\r\n    SessionMemory --&gt;|history + preferences on next message| Understand\r\n    Recommend --&gt;|SQL filters and catalog lookup| SQLite[(\&quot;SQLite&lt;br/&gt;products + request_logs\&quot;)]\r\n    SQLite --&gt;|matching products| Recommend\r\n    DirectRecommend --&gt;|catalog filters| SQLite\r\n    SQLite --&gt;|matching products| DirectRecommend\r\n    Compare --&gt;|find products by name| SQLite\r\n    Recommend -.-&gt;|optional semantic shortlist| Chroma[(\&quot;Chroma vector index\&quot;)]\r\n    Chroma -.-&gt;|matching product IDs| Recommend\r\n    DirectRecommend -.-&gt;|optional needs_text search| Chroma\r\n    Chroma -.-&gt;|matching product IDs| DirectRecommend\r\n\r\n    Answer --&gt; SaveTurn[\&quot;Save conversation turn\&quot;]\r\n    DirectReply --&gt; SaveTurn\r\n    SaveTurn --&gt; SessionMemory\r\n    SaveTurn --&gt; CacheWriteCheck{\&quot;First message?\&quot;}\r\n    CacheWriteCheck --&gt;|yes| RedisWrite[\&quot;Cache answer\&quot;]\r\n    CacheWriteCheck --&gt;|no| LogRequest\r\n    RedisWrite --&gt;|SETEX| Redis\r\n    RedisWrite --&gt; LogRequest\r\n    SaveCachedTurn --&gt; SessionMemory\r\n    SaveCachedTurn --&gt; LogRequest\r\n    LogRequest --&gt; SQLite\r\n    LogRequest --&gt;|reply + products| ChatUI\r\n\r\n    DashboardUI --&gt;|password header| AnalyticsRoute\r\n    AnalyticsRoute --&gt;|read request_logs| SQLite\r\n    AnalyticsRoute --&gt;|analytics summary| DashboardUI\r\n\r\n    CatalogCSV[\&quot;backend/data/catalog.csv\&quot;] --&gt; Seed[\&quot;Seed command\&quot;]\r\n    Seed --&gt;|populate products| SQLite\r\n    SQLite --&gt; BuildIndex[\&quot;Build semantic index\&quot;]\r\n    BuildIndex --&gt;|product documents| Chroma\r\n\r\n    classDef ai fill:#eeeaff,stroke:#7165d8,color:#28205f\r\n    classDef python fill:#e3f6ef,stroke:#28a17d,color:#075b45\r\n    classDef store fill:#fff6df,stroke:#d6a838,color:#60470b\r\n    class Understand,Answer ai\r\n    class ProductsRoute,ChatRoute,AnalyticsRoute,Recommend,Compare,DirectReply,SaveTurn,LogRequest,Seed,BuildIndex python\r\n    class SQLite,Redis,SessionMemory,Chroma store&quot;,&#xa;  &quot;config&quot;: null&#xa;}" id="Ff3BhUqmqREbP4-li50w-0">
          <mxCell connectable="0" parent="LRxd4neYuS63YanCZEAL-1" style="group;transparentBounds=1;editIcon=1;lockedGroup=0;groupPadding=10;" vertex="1">
            <mxGeometry as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="React frontend" mermaidId="n:Browser" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;verticalAlign=top;fillColor=light-dark(#ffffde,#1f2020);strokeColor=light-dark(#aaaa33,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="React frontend" id="LRxd4neYuS63YanCZEAL-2">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;whiteSpace=wrap;strokeWidth=1;verticalAlign=top;fillColor=light-dark(#ffffde,#1f2020);strokeColor=light-dark(#aaaa33,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="401" width="253" x="132" y="1017" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Product catalog" mermaidId="n:CatalogUI" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Product catalog" id="LRxd4neYuS63YanCZEAL-3">
          <mxCell parent="LRxd4neYuS63YanCZEAL-2" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="172" x="41" y="322" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Shopping chat" mermaidId="n:ChatUI" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Shopping chat" id="LRxd4neYuS63YanCZEAL-4">
          <mxCell parent="LRxd4neYuS63YanCZEAL-2" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="160" x="47" y="45" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Admin dashboard" mermaidId="n:DashboardUI" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Admin dashboard" id="LRxd4neYuS63YanCZEAL-5">
          <mxCell parent="LRxd4neYuS63YanCZEAL-2" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="183" x="35" y="209" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="FastAPI API" mermaidId="n:API" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;verticalAlign=top;fillColor=light-dark(#ffffde,#1f2020);strokeColor=light-dark(#aaaa33,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="FastAPI API" id="LRxd4neYuS63YanCZEAL-6">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;whiteSpace=wrap;strokeWidth=1;verticalAlign=top;fillColor=light-dark(#ffffde,#1f2020);strokeColor=light-dark(#aaaa33,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="351" width="6536" x="562" y="1067" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="POST /api/v1/recommend&#xa;structured recommendation" mermaidId="n:RecommendRoute" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="POST /api/v1/recommend&#xa;structured recommendation" id="LRxd4neYuS63YanCZEAL-7">
          <mxCell parent="LRxd4neYuS63YanCZEAL-6" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="73" width="261" x="6240" y="166" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="GET /api/v1/products" mermaidId="n:ProductsRoute" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="GET /api/v1/products" id="LRxd4neYuS63YanCZEAL-8">
          <mxCell parent="LRxd4neYuS63YanCZEAL-6" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="219" x="46" y="272" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="POST /api/v1/chat" mermaidId="n:ChatRoute" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="POST /api/v1/chat" id="LRxd4neYuS63YanCZEAL-9">
          <mxCell parent="LRxd4neYuS63YanCZEAL-6" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="196" x="57" y="45" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="GET /api/v1/analytics&#xa;admin password required" mermaidId="n:AnalyticsRoute" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="GET /api/v1/analytics&#xa;admin password required" id="LRxd4neYuS63YanCZEAL-10">
          <mxCell parent="LRxd4neYuS63YanCZEAL-6" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="73" width="240" x="35" y="149" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="LangGraph chat workflow" mermaidId="n:Agent" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;verticalAlign=top;fillColor=light-dark(#ffffde,#1f2020);strokeColor=light-dark(#aaaa33,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="LangGraph chat workflow" id="LRxd4neYuS63YanCZEAL-11">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;whiteSpace=wrap;strokeWidth=1;verticalAlign=top;fillColor=light-dark(#ffffde,#1f2020);strokeColor=light-dark(#aaaa33,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="424" width="1487" x="3003" y="113" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Understand intent and preferences&#xa;Groq LLM" mermaidId="n:Understand" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#eeeaff;strokeColor=#7165d8;fontColor=#28205f;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Understand intent and preferences&#xa;Groq LLM" id="LRxd4neYuS63YanCZEAL-12">
          <mxCell parent="LRxd4neYuS63YanCZEAL-11" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#eeeaff;strokeColor=#7165d8;fontColor=#28205f;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="73" width="311" x="35" y="147" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Intent" mermaidId="n:Intent" mermaidBaseStyle="rhombus;html=1;strokeWidth=1;whiteSpace=wrap;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Intent" id="LRxd4neYuS63YanCZEAL-13">
          <mxCell parent="LRxd4neYuS63YanCZEAL-11" style="rhombus;html=1;strokeWidth=1;whiteSpace=wrap;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="85" width="85" x="523" y="141" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Search, filter, score and rank&#xa;products" mermaidId="n:Recommend" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Search, filter, score and rank&#xa;products" id="LRxd4neYuS63YanCZEAL-14">
          <mxCell parent="LRxd4neYuS63YanCZEAL-11" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="73" width="268" x="761" y="168" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Find named products and compare&#xa;same-category check" mermaidId="n:Compare" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Find named products and compare&#xa;same-category check" id="LRxd4neYuS63YanCZEAL-15">
          <mxCell parent="LRxd4neYuS63YanCZEAL-11" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="73" width="308" x="741" y="45" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Use direct reply from understanding" mermaidId="n:DirectReply" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Use direct reply from understanding" id="LRxd4neYuS63YanCZEAL-16">
          <mxCell parent="LRxd4neYuS63YanCZEAL-11" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="320" x="1116" y="345" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Write answer&#xa;Groq LLM; validate prices or use fallback" mermaidId="n:Answer" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#eeeaff;strokeColor=#7165d8;fontColor=#28205f;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Write answer&#xa;Groq LLM; validate prices or use fallback" id="LRxd4neYuS63YanCZEAL-17">
          <mxCell parent="LRxd4neYuS63YanCZEAL-11" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#eeeaff;strokeColor=#7165d8;fontColor=#28205f;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="73" width="353" x="1099" y="213" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:Understand-&gt;Intent#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.51;entryX=0;entryY=0.51;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-82">
          <mxCell edge="1" parent="LRxd4neYuS63YanCZEAL-11" source="LRxd4neYuS63YanCZEAL-12" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.51;entryX=0;entryY=0.51;" target="LRxd4neYuS63YanCZEAL-13">
            <mxGeometry relative="1" as="geometry">
              <Array as="points" />
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="recommend" mermaidId="e:Intent-&gt;Recommend#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.99;exitY=0.6;entryX=0;entryY=0.51;" mermaidBaseValue="recommend" id="LRxd4neYuS63YanCZEAL-83">
          <mxCell edge="1" parent="LRxd4neYuS63YanCZEAL-11" source="LRxd4neYuS63YanCZEAL-13" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.99;exitY=0.6;entryX=0;entryY=0.51;" target="LRxd4neYuS63YanCZEAL-14">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="674" y="205" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="compare" mermaidId="e:Intent-&gt;Compare#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.99;exitY=0.04;entryX=0;entryY=0.51;" mermaidBaseValue="compare" id="LRxd4neYuS63YanCZEAL-84">
          <mxCell edge="1" parent="LRxd4neYuS63YanCZEAL-11" source="LRxd4neYuS63YanCZEAL-13" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.99;exitY=0.04;entryX=0;entryY=0.51;" target="LRxd4neYuS63YanCZEAL-15">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="674" y="82" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="other" mermaidId="e:Intent-&gt;DirectReply#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.79;exitY=1;entryX=0;entryY=0.5;" mermaidBaseValue="other" id="LRxd4neYuS63YanCZEAL-85">
          <mxCell edge="1" parent="LRxd4neYuS63YanCZEAL-11" source="LRxd4neYuS63YanCZEAL-13" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.79;exitY=1;entryX=0;entryY=0.5;" target="LRxd4neYuS63YanCZEAL-16">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="674" y="372" />
                <mxPoint x="895" y="372" />
                <mxPoint x="1074" y="372" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:Recommend-&gt;Answer#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.86;entryX=0;entryY=0.38;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-86">
          <mxCell edge="1" parent="LRxd4neYuS63YanCZEAL-11" source="LRxd4neYuS63YanCZEAL-14" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.86;entryX=0;entryY=0.38;" target="LRxd4neYuS63YanCZEAL-17">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="1074" y="240" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:Compare-&gt;Answer#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.6;exitY=1;entryX=0.06;entryY=1;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-87">
          <mxCell edge="1" parent="LRxd4neYuS63YanCZEAL-11" source="LRxd4neYuS63YanCZEAL-15" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.6;exitY=1;entryX=0.06;entryY=1;" target="LRxd4neYuS63YanCZEAL-17">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="1074" y="297" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="Shopper" mermaidId="n:Shopper" mermaidBaseStyle="html=1;rounded=1;whiteSpace=wrap;arcSize=50;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Shopper" id="LRxd4neYuS63YanCZEAL-18">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;rounded=1;whiteSpace=wrap;arcSize=50;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="39" width="82" x="10" y="1083" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Admin" mermaidId="n:Admin" mermaidBaseStyle="html=1;rounded=1;whiteSpace=wrap;arcSize=50;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Admin" id="LRxd4neYuS63YanCZEAL-19">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;rounded=1;whiteSpace=wrap;arcSize=50;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="39" width="69" x="17" y="1242" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="API client" mermaidId="n:APIClient" mermaidBaseStyle="html=1;rounded=1;whiteSpace=wrap;arcSize=50;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="API client" id="LRxd4neYuS63YanCZEAL-20">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;rounded=1;whiteSpace=wrap;arcSize=50;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="39" width="93" x="6624" y="10" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Filter, rank and compare&#xa;without chat generation" mermaidId="n:DirectRecommend" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Filter, rank and compare&#xa;without chat generation" id="LRxd4neYuS63YanCZEAL-21">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="73" width="237" x="6107" y="740" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="First message?" mermaidId="n:CacheCheck" mermaidBaseStyle="rhombus;html=1;strokeWidth=1;whiteSpace=wrap;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="First message?" id="LRxd4neYuS63YanCZEAL-22">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="rhombus;html=1;strokeWidth=1;whiteSpace=wrap;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="181" width="181" x="887" y="483" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Read cached answer" mermaidId="n:RedisRead" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Read cached answer" id="LRxd4neYuS63YanCZEAL-23">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="205" x="1141" y="683" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Optional Redis cache" mermaidId="n:Redis" mermaidBaseStyle="html=1;shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;strokeWidth=1;whiteSpace=wrap;fillColor=#fff6df;strokeColor=#d6a838;fontColor=#60470b;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Optional Redis cache" id="LRxd4neYuS63YanCZEAL-24">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;strokeWidth=1;whiteSpace=wrap;fillColor=#fff6df;strokeColor=#d6a838;fontColor=#60470b;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="67" width="165" x="1425" y="676" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Cached answer?" mermaidId="n:CacheHit" mermaidBaseStyle="rhombus;html=1;strokeWidth=1;whiteSpace=wrap;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Cached answer?" id="LRxd4neYuS63YanCZEAL-25">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="rhombus;html=1;strokeWidth=1;whiteSpace=wrap;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="197" width="197" x="1640" y="522" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Save cached conversation turn" mermaidId="n:SaveCachedTurn" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Save cached conversation turn" id="LRxd4neYuS63YanCZEAL-26">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="279" x="1910" y="720" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Conversation history and preferences&#xa;in server RAM" mermaidId="n:SessionMemory" mermaidBaseStyle="html=1;shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;strokeWidth=1;whiteSpace=wrap;fillColor=#fff6df;strokeColor=#d6a838;fontColor=#60470b;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Conversation history and preferences&#xa;in server RAM" id="LRxd4neYuS63YanCZEAL-27">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;strokeWidth=1;whiteSpace=wrap;fillColor=#fff6df;strokeColor=#d6a838;fontColor=#60470b;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="81" width="282" x="2405" y="707" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="SQLite&#xa;products + request_logs" mermaidId="n:SQLite" mermaidBaseStyle="html=1;shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;strokeWidth=1;whiteSpace=wrap;fillColor=#fff6df;strokeColor=#d6a838;fontColor=#60470b;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="SQLite&#xa;products + request_logs" id="LRxd4neYuS63YanCZEAL-28">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;strokeWidth=1;whiteSpace=wrap;fillColor=#fff6df;strokeColor=#d6a838;fontColor=#60470b;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="81" width="186" x="5738" y="660" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Chroma vector index" mermaidId="n:Chroma" mermaidBaseStyle="html=1;shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;strokeWidth=1;whiteSpace=wrap;fillColor=#fff6df;strokeColor=#d6a838;fontColor=#60470b;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Chroma vector index" id="LRxd4neYuS63YanCZEAL-29">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;strokeWidth=1;whiteSpace=wrap;fillColor=#fff6df;strokeColor=#d6a838;fontColor=#60470b;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="67" width="164" x="6588" y="559" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Save conversation turn" mermaidId="n:SaveTurn" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Save conversation turn" id="LRxd4neYuS63YanCZEAL-30">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="224" x="4530" y="480" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="First message?" mermaidId="n:CacheWriteCheck" mermaidBaseStyle="rhombus;html=1;strokeWidth=1;whiteSpace=wrap;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="First message?" id="LRxd4neYuS63YanCZEAL-31">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="rhombus;html=1;strokeWidth=1;whiteSpace=wrap;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="181" width="181" x="4821" y="417" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Cache answer" mermaidId="n:RedisWrite" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Cache answer" id="LRxd4neYuS63YanCZEAL-32">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="159" x="5136" y="603" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="LogRequest" mermaidId="n:LogRequest" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="LogRequest" id="LRxd4neYuS63YanCZEAL-33">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="141" x="5404" y="610" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="backend/data/catalog.csv" mermaidId="n:CatalogCSV" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="backend/data/catalog.csv" id="LRxd4neYuS63YanCZEAL-34">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="249" x="5091" y="789" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Seed command" mermaidId="n:Seed" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Seed command" id="LRxd4neYuS63YanCZEAL-35">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="168" x="5390" y="789" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="Build semantic index" mermaidId="n:BuildIndex" mermaidBaseStyle="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" mermaidBaseValue="Build semantic index" id="LRxd4neYuS63YanCZEAL-36">
          <mxCell parent="Ff3BhUqmqREbP4-li50w-0" style="html=1;whiteSpace=wrap;strokeWidth=1;fillColor=#e3f6ef;strokeColor=#28a17d;fontColor=#075b45;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
            <mxGeometry height="54" width="209" x="6121" y="139" as="geometry" />
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:Shopper-&gt;CatalogUI#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.56;exitY=1;entryX=0;entryY=0.5;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-37">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-18" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.56;exitY=1;entryX=0;entryY=0.5;" target="LRxd4neYuS63YanCZEAL-3">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="117" y="1366" />
                <mxPoint x="142" y="1366" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:Shopper-&gt;ChatUI#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.28;entryX=0;entryY=0.5;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-38">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-18" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.28;entryX=0;entryY=0.5;" target="LRxd4neYuS63YanCZEAL-4">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="117" y="1089" />
                <mxPoint x="142" y="1089" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:Admin-&gt;DashboardUI#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.38;entryX=0;entryY=0.5;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-39">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-19" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.38;entryX=0;entryY=0.5;" target="LRxd4neYuS63YanCZEAL-5">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="117" y="1253" />
                <mxPoint x="142" y="1253" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:APIClient-&gt;RecommendRoute#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.52;exitY=1;entryX=0;entryY=0.21;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-40">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-20" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.52;exitY=1;entryX=0;entryY=0.21;" target="LRxd4neYuS63YanCZEAL-7">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="6777" y="1244" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="browse products" mermaidId="e:CatalogUI-&gt;ProductsRoute#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.7407407407407407;entryX=0;entryY=0.7407407407407407;curved=1;exitX=1;exitY=0.74;entryX=0;entryY=0.74;" mermaidBaseValue="browse products" id="LRxd4neYuS63YanCZEAL-41">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-3" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.74;entryX=0;entryY=0.74;" target="LRxd4neYuS63YanCZEAL-8">
            <mxGeometry relative="1" as="geometry">
              <mxPoint as="offset" />
              <Array as="points">
                <mxPoint x="477" y="1437" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="catalog results" mermaidId="e:ProductsRoute-&gt;CatalogUI#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.2592592592592593;entryX=1;entryY=0.2592592592592593;curved=1;exitX=0;exitY=0.26;entryX=1;entryY=0.26;" mermaidBaseValue="catalog results" id="LRxd4neYuS63YanCZEAL-42">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-8" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.26;entryX=1;entryY=0.26;" target="LRxd4neYuS63YanCZEAL-3">
            <mxGeometry relative="1" as="geometry">
              <mxPoint as="offset" />
              <Array as="points">
                <mxPoint x="477" y="1302" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:RecommendRoute-&gt;DirectRecommend#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.79;entryX=0.57;entryY=1;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-43">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-7" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.79;entryX=0.57;entryY=1;" target="LRxd4neYuS63YanCZEAL-21">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="6777" y="1295" />
                <mxPoint x="6670" y="1295" />
                <mxPoint x="6466" y="1295" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="recommendation result" mermaidId="e:DirectRecommend-&gt;APIClient#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.55;exitY=0;entryX=0;entryY=0.51;" mermaidBaseValue="recommendation result" id="LRxd4neYuS63YanCZEAL-44">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-21" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.55;exitY=0;entryX=0;entryY=0.51;" target="LRxd4neYuS63YanCZEAL-20">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="6466" y="30" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="message + session ID" mermaidId="e:ChatUI-&gt;ChatRoute#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.89;exitY=1;entryX=0;entryY=0.5;" mermaidBaseValue="message + session ID" id="LRxd4neYuS63YanCZEAL-45">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-4" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.89;exitY=1;entryX=0;entryY=0.5;" target="LRxd4neYuS63YanCZEAL-9">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="375" y="1139" />
                <mxPoint x="474" y="1139" />
                <mxPoint x="572" y="1139" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:ChatRoute-&gt;CacheCheck#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0.4;entryY=1;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-46">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-9" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0.4;entryY=1;" target="LRxd4neYuS63YanCZEAL-22">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="862" y="1139" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="yes" mermaidId="e:CacheCheck-&gt;RedisRead#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.97;exitY=1;entryX=0;entryY=0.5;" mermaidBaseValue="yes" id="LRxd4neYuS63YanCZEAL-47">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-22" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.97;exitY=1;entryX=0;entryY=0.5;" target="LRxd4neYuS63YanCZEAL-23">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="1104" y="710" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="no" mermaidId="e:CacheCheck-&gt;Understand#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.62;exitY=0;entryX=0.41;entryY=0;" mermaidBaseValue="no" id="LRxd4neYuS63YanCZEAL-48">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-22" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.62;exitY=0;entryX=0.41;entryY=0;" target="LRxd4neYuS63YanCZEAL-12">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="1104" y="54" />
                <mxPoint x="1243" y="54" />
                <mxPoint x="1385" y="54" />
                <mxPoint x="1507" y="54" />
                <mxPoint x="1615" y="54" />
                <mxPoint x="1738" y="54" />
                <mxPoint x="1873" y="54" />
                <mxPoint x="2049" y="54" />
                <mxPoint x="2297" y="54" />
                <mxPoint x="2546" y="54" />
                <mxPoint x="2850" y="54" />
                <mxPoint x="3013" y="54" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="GET" mermaidId="e:RedisRead-&gt;Redis#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.51;" mermaidBaseValue="GET" id="LRxd4neYuS63YanCZEAL-49">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-23" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.51;" target="LRxd4neYuS63YanCZEAL-24">
            <mxGeometry relative="1" as="geometry">
              <Array as="points" />
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:Redis-&gt;CacheHit#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.75;exitY=0;entryX=0;entryY=0.5;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-50">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-24" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.75;exitY=0;entryX=0;entryY=0.5;" target="LRxd4neYuS63YanCZEAL-25">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="1615" y="621" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="yes" mermaidId="e:CacheHit-&gt;SaveCachedTurn#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.97;entryX=0;entryY=0.5;" mermaidBaseValue="yes" id="LRxd4neYuS63YanCZEAL-51">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-25" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.97;entryX=0;entryY=0.5;" target="LRxd4neYuS63YanCZEAL-26">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="1873" y="747" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="no or Redis unavailable" mermaidId="e:CacheHit-&gt;Understand#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.71;exitY=0;entryX=0;entryY=0.51;" mermaidBaseValue="no or Redis unavailable" id="LRxd4neYuS63YanCZEAL-52">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-25" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.71;exitY=0;entryX=0;entryY=0.51;" target="LRxd4neYuS63YanCZEAL-12">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="1873" y="297" />
                <mxPoint x="2049" y="297" />
                <mxPoint x="2297" y="297" />
                <mxPoint x="2546" y="297" />
                <mxPoint x="2850" y="297" />
                <mxPoint x="3013" y="297" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="history + preferences on next message" mermaidId="e:SessionMemory-&gt;Understand#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.71;exitY=0;entryX=0.41;entryY=1;" mermaidBaseValue="history + preferences on next message" id="LRxd4neYuS63YanCZEAL-53">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-27" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.71;exitY=0;entryX=0.41;entryY=1;" target="LRxd4neYuS63YanCZEAL-12">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="2850" y="541" />
                <mxPoint x="3013" y="541" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="SQL filters and catalog lookup" mermaidId="e:Recommend-&gt;SQLite#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.678082191780822;entryX=0;entryY=0.6604938271604939;curved=1;exitX=1;exitY=0.68;entryX=0;entryY=0.66;" mermaidBaseValue="SQL filters and catalog lookup" id="LRxd4neYuS63YanCZEAL-54">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-14" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.68;entryX=0;entryY=0.66;" target="LRxd4neYuS63YanCZEAL-28">
            <mxGeometry relative="1" as="geometry">
              <mxPoint as="offset" />
              <Array as="points">
                <mxPoint x="4885" y="628" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="matching products" mermaidId="e:SQLite-&gt;Recommend#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.3395061728395062;entryX=1;entryY=0.3219178082191781;curved=1;exitX=0;exitY=0.34;entryX=1;entryY=0.32;" mermaidBaseValue="matching products" id="LRxd4neYuS63YanCZEAL-55">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-28" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.34;entryX=1;entryY=0.32;" target="LRxd4neYuS63YanCZEAL-14">
            <mxGeometry relative="1" as="geometry">
              <mxPoint as="offset" />
              <Array as="points">
                <mxPoint x="4885" y="431" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="catalog filters" mermaidId="e:DirectRecommend-&gt;SQLite#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.678082191780822;entryX=1;entryY=0.6604938271604939;curved=1;exitX=0;exitY=0.68;entryX=1;entryY=0.66;" mermaidBaseValue="catalog filters" id="LRxd4neYuS63YanCZEAL-56">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-21" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.68;entryX=1;entryY=0.66;" target="LRxd4neYuS63YanCZEAL-28">
            <mxGeometry relative="1" as="geometry">
              <mxPoint as="offset" />
              <Array as="points">
                <mxPoint x="6016" y="801" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="matching products" mermaidId="e:SQLite-&gt;DirectRecommend#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.3395061728395062;entryX=0;entryY=0.3219178082191781;curved=1;exitX=1;exitY=0.34;entryX=0;entryY=0.32;" mermaidBaseValue="matching products" id="LRxd4neYuS63YanCZEAL-57">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-28" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.34;entryX=0;entryY=0.32;" target="LRxd4neYuS63YanCZEAL-21">
            <mxGeometry relative="1" as="geometry">
              <mxPoint as="offset" />
              <Array as="points">
                <mxPoint x="6016" y="660" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="find products by name" mermaidId="e:Compare-&gt;SQLite#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.96;exitY=1;entryX=0.41;entryY=0;" mermaidBaseValue="find products by name" id="LRxd4neYuS63YanCZEAL-58">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-15" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.96;exitY=1;entryX=0.41;entryY=0;" target="LRxd4neYuS63YanCZEAL-28">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="4077" y="241" />
                <mxPoint x="4279" y="241" />
                <mxPoint x="4480" y="241" />
                <mxPoint x="4505" y="241" />
                <mxPoint x="4642" y="241" />
                <mxPoint x="4779" y="241" />
                <mxPoint x="4911" y="241" />
                <mxPoint x="5055" y="241" />
                <mxPoint x="5216" y="241" />
                <mxPoint x="5365" y="241" />
                <mxPoint x="5474" y="241" />
                <mxPoint x="5648" y="241" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="optional semantic shortlist" mermaidId="e:Recommend-&gt;Chroma#0" mermaidBaseStyle="curved=1;dashed=1;dashPattern=2 3;fixDash=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.678082191780822;entryX=0;entryY=0.6940298507462687;curved=1;exitX=1;exitY=0.68;entryX=0;entryY=0.69;" mermaidBaseValue="optional semantic shortlist" id="LRxd4neYuS63YanCZEAL-59">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-14" style="curved=1;dashed=1;dashPattern=2 3;fixDash=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.68;entryX=0;entryY=0.69;" target="LRxd4neYuS63YanCZEAL-29">
            <mxGeometry relative="1" as="geometry">
              <mxPoint as="offset" />
              <Array as="points">
                <mxPoint x="5310" y="563" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="matching product IDs" mermaidId="e:Chroma-&gt;Recommend#0" mermaidBaseStyle="curved=1;dashed=1;dashPattern=2 3;fixDash=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.30597014925373134;entryX=1;entryY=0.3219178082191781;curved=1;exitX=0;exitY=0.31;entryX=1;entryY=0.32;" mermaidBaseValue="matching product IDs" id="LRxd4neYuS63YanCZEAL-60">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-29" style="curved=1;dashed=1;dashPattern=2 3;fixDash=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.31;entryX=1;entryY=0.32;" target="LRxd4neYuS63YanCZEAL-14">
            <mxGeometry relative="1" as="geometry">
              <mxPoint as="offset" />
              <Array as="points">
                <mxPoint x="5310" y="367" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="optional needs_text search" mermaidId="e:DirectRecommend-&gt;Chroma#0" mermaidBaseStyle="curved=1;dashed=1;dashPattern=2 3;fixDash=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.678082191780822;entryX=0;entryY=0.6940298507462687;curved=1;exitX=1;exitY=0.68;entryX=0;entryY=0.69;" mermaidBaseValue="optional needs_text search" id="LRxd4neYuS63YanCZEAL-61">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-21" style="curved=1;dashed=1;dashPattern=2 3;fixDash=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.68;entryX=0;entryY=0.69;" target="LRxd4neYuS63YanCZEAL-29">
            <mxGeometry relative="1" as="geometry">
              <mxPoint as="offset" />
              <Array as="points">
                <mxPoint x="6466" y="794" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="matching product IDs" mermaidId="e:Chroma-&gt;DirectRecommend#0" mermaidBaseStyle="curved=1;dashed=1;dashPattern=2 3;fixDash=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.30597014925373134;entryX=1;entryY=0.3219178082191781;curved=1;exitX=0;exitY=0.31;entryX=1;entryY=0.32;" mermaidBaseValue="matching product IDs" id="LRxd4neYuS63YanCZEAL-62">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-29" style="curved=1;dashed=1;dashPattern=2 3;fixDash=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.31;entryX=1;entryY=0.32;" target="LRxd4neYuS63YanCZEAL-21">
            <mxGeometry relative="1" as="geometry">
              <mxPoint as="offset" />
              <Array as="points">
                <mxPoint x="6466" y="597" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:Answer-&gt;SaveTurn#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.51;entryX=0.39;entryY=0;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-63">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-17" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.51;entryX=0.39;entryY=0;" target="LRxd4neYuS63YanCZEAL-30">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="4480" y="363" />
                <mxPoint x="4505" y="363" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:DirectReply-&gt;SaveTurn#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.17;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-64">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-16" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.17;" target="LRxd4neYuS63YanCZEAL-30">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="4480" y="485" />
                <mxPoint x="4505" y="485" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:SaveTurn-&gt;SessionMemory#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.25;exitY=1;entryX=1;entryY=0.67;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-65">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-30" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.25;exitY=1;entryX=1;entryY=0.67;" target="LRxd4neYuS63YanCZEAL-27">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="4505" y="574" />
                <mxPoint x="4480" y="777" />
                <mxPoint x="4279" y="777" />
                <mxPoint x="4077" y="777" />
                <mxPoint x="3898" y="777" />
                <mxPoint x="3677" y="777" />
                <mxPoint x="3568" y="777" />
                <mxPoint x="3437" y="777" />
                <mxPoint x="3193" y="777" />
                <mxPoint x="3013" y="777" />
                <mxPoint x="2850" y="777" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:SaveTurn-&gt;CacheWriteCheck#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.5;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-66">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-30" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.5;" target="LRxd4neYuS63YanCZEAL-31">
            <mxGeometry relative="1" as="geometry">
              <Array as="points" />
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="yes" mermaidId="e:CacheWriteCheck-&gt;RedisWrite#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.69;entryX=0.09;entryY=0;" mermaidBaseValue="yes" id="LRxd4neYuS63YanCZEAL-67">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-31" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.69;entryX=0.09;entryY=0;" target="LRxd4neYuS63YanCZEAL-32">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="5055" y="563" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="no" mermaidId="e:CacheWriteCheck-&gt;LogRequest#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.89;exitY=0;entryX=0.43;entryY=0;" mermaidBaseValue="no" id="LRxd4neYuS63YanCZEAL-68">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-31" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.89;exitY=0;entryX=0.43;entryY=0;" target="LRxd4neYuS63YanCZEAL-33">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="5055" y="323" />
                <mxPoint x="5216" y="323" />
                <mxPoint x="5365" y="323" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="SETEX" mermaidId="e:RedisWrite-&gt;Redis#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.69;entryX=0.64;entryY=1;" mermaidBaseValue="SETEX" id="LRxd4neYuS63YanCZEAL-69">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-32" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.69;entryX=0.64;entryY=1;" target="LRxd4neYuS63YanCZEAL-24">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="5055" y="651" />
                <mxPoint x="4911" y="651" />
                <mxPoint x="4779" y="651" />
                <mxPoint x="4642" y="651" />
                <mxPoint x="4505" y="651" />
                <mxPoint x="4480" y="859" />
                <mxPoint x="4279" y="859" />
                <mxPoint x="4077" y="859" />
                <mxPoint x="3898" y="859" />
                <mxPoint x="3677" y="859" />
                <mxPoint x="3568" y="859" />
                <mxPoint x="3437" y="859" />
                <mxPoint x="3193" y="859" />
                <mxPoint x="3013" y="859" />
                <mxPoint x="2850" y="859" />
                <mxPoint x="2546" y="859" />
                <mxPoint x="2297" y="859" />
                <mxPoint x="2049" y="859" />
                <mxPoint x="1873" y="859" />
                <mxPoint x="1738" y="859" />
                <mxPoint x="1615" y="859" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:RedisWrite-&gt;LogRequest#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.41;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-70">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-32" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.41;" target="LRxd4neYuS63YanCZEAL-33">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="5365" y="630" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:SaveCachedTurn-&gt;SessionMemory#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.49;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-71">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-26" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.49;" target="LRxd4neYuS63YanCZEAL-27">
            <mxGeometry relative="1" as="geometry">
              <Array as="points" />
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:SaveCachedTurn-&gt;LogRequest#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.67;exitY=1;entryX=0.12;entryY=1;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-72">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-26" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.67;exitY=1;entryX=0.12;entryY=1;" target="LRxd4neYuS63YanCZEAL-33">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="2297" y="888" />
                <mxPoint x="2546" y="888" />
                <mxPoint x="2850" y="888" />
                <mxPoint x="3013" y="888" />
                <mxPoint x="3193" y="888" />
                <mxPoint x="3437" y="888" />
                <mxPoint x="3568" y="888" />
                <mxPoint x="3677" y="888" />
                <mxPoint x="3898" y="888" />
                <mxPoint x="4077" y="888" />
                <mxPoint x="4279" y="888" />
                <mxPoint x="4480" y="888" />
                <mxPoint x="4505" y="692" />
                <mxPoint x="4642" y="692" />
                <mxPoint x="4779" y="692" />
                <mxPoint x="4911" y="692" />
                <mxPoint x="5055" y="692" />
                <mxPoint x="5216" y="692" />
                <mxPoint x="5365" y="692" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:LogRequest-&gt;SQLite#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.1;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-73">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-33" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.1;" target="LRxd4neYuS63YanCZEAL-28">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="5648" y="637" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="reply + products" mermaidId="e:LogRequest-&gt;ChatUI#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.28;exitY=1;entryX=0.64;entryY=0;" mermaidBaseValue="reply + products" id="LRxd4neYuS63YanCZEAL-74">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-33" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.28;exitY=1;entryX=0.64;entryY=0;" target="LRxd4neYuS63YanCZEAL-4">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="5365" y="733" />
                <mxPoint x="5216" y="733" />
                <mxPoint x="5055" y="733" />
                <mxPoint x="4911" y="733" />
                <mxPoint x="4779" y="733" />
                <mxPoint x="4642" y="733" />
                <mxPoint x="4505" y="733" />
                <mxPoint x="4480" y="951" />
                <mxPoint x="4279" y="951" />
                <mxPoint x="4077" y="951" />
                <mxPoint x="3898" y="951" />
                <mxPoint x="3677" y="951" />
                <mxPoint x="3568" y="951" />
                <mxPoint x="3437" y="951" />
                <mxPoint x="3193" y="951" />
                <mxPoint x="3013" y="951" />
                <mxPoint x="2850" y="951" />
                <mxPoint x="2546" y="951" />
                <mxPoint x="2297" y="951" />
                <mxPoint x="2049" y="951" />
                <mxPoint x="1873" y="951" />
                <mxPoint x="1738" y="951" />
                <mxPoint x="1615" y="951" />
                <mxPoint x="1507" y="951" />
                <mxPoint x="1385" y="951" />
                <mxPoint x="1243" y="951" />
                <mxPoint x="1104" y="951" />
                <mxPoint x="977" y="951" />
                <mxPoint x="862" y="951" />
                <mxPoint x="717" y="951" />
                <mxPoint x="572" y="951" />
                <mxPoint x="474" y="951" />
                <mxPoint x="375" y="951" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="password header" mermaidId="e:DashboardUI-&gt;AnalyticsRoute#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.7407407407407407;entryX=0;entryY=0.678082191780822;curved=1;exitX=1;exitY=0.74;entryX=0;entryY=0.68;" mermaidBaseValue="password header" id="LRxd4neYuS63YanCZEAL-75">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-5" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.74;entryX=0;entryY=0.68;" target="LRxd4neYuS63YanCZEAL-10">
            <mxGeometry relative="1" as="geometry">
              <mxPoint as="offset" />
              <Array as="points">
                <mxPoint x="474" y="1325" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="read request_logs" mermaidId="e:AnalyticsRoute-&gt;SQLite#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.51;entryX=0.43;entryY=1;" mermaidBaseValue="read request_logs" id="LRxd4neYuS63YanCZEAL-76">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-10" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.51;entryX=0.43;entryY=1;" target="LRxd4neYuS63YanCZEAL-28">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="862" y="1253" />
                <mxPoint x="977" y="1253" />
                <mxPoint x="1104" y="1253" />
                <mxPoint x="1243" y="1253" />
                <mxPoint x="1385" y="1253" />
                <mxPoint x="1507" y="1253" />
                <mxPoint x="1615" y="1253" />
                <mxPoint x="1738" y="1253" />
                <mxPoint x="1873" y="1253" />
                <mxPoint x="2049" y="1253" />
                <mxPoint x="2297" y="1253" />
                <mxPoint x="2546" y="1253" />
                <mxPoint x="2850" y="1253" />
                <mxPoint x="3013" y="1253" />
                <mxPoint x="3193" y="1253" />
                <mxPoint x="3437" y="1253" />
                <mxPoint x="3568" y="1253" />
                <mxPoint x="3677" y="1253" />
                <mxPoint x="3898" y="1253" />
                <mxPoint x="4077" y="1253" />
                <mxPoint x="4279" y="1253" />
                <mxPoint x="4480" y="1253" />
                <mxPoint x="4505" y="1253" />
                <mxPoint x="4642" y="1253" />
                <mxPoint x="4779" y="1253" />
                <mxPoint x="4911" y="1253" />
                <mxPoint x="5055" y="1253" />
                <mxPoint x="5216" y="1253" />
                <mxPoint x="5365" y="1253" />
                <mxPoint x="5474" y="1253" />
                <mxPoint x="5648" y="1253" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="analytics summary" mermaidId="e:AnalyticsRoute-&gt;DashboardUI#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.3219178082191781;entryX=1;entryY=0.2592592592592593;curved=1;exitX=0;exitY=0.32;entryX=1;entryY=0.26;" mermaidBaseValue="analytics summary" id="LRxd4neYuS63YanCZEAL-77">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-10" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0;exitY=0.32;entryX=1;entryY=0.26;" target="LRxd4neYuS63YanCZEAL-5">
            <mxGeometry relative="1" as="geometry">
              <mxPoint as="offset" />
              <Array as="points">
                <mxPoint x="474" y="1174" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:CatalogCSV-&gt;Seed#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.5;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-78">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-34" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0;entryY=0.5;" target="LRxd4neYuS63YanCZEAL-35">
            <mxGeometry relative="1" as="geometry">
              <Array as="points" />
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="populate products" mermaidId="e:Seed-&gt;SQLite#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0.16;entryY=1;" mermaidBaseValue="populate products" id="LRxd4neYuS63YanCZEAL-79">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-35" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=1;exitY=0.5;entryX=0.16;entryY=1;" target="LRxd4neYuS63YanCZEAL-28">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="5648" y="816" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="" mermaidId="e:SQLite-&gt;BuildIndex#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.58;exitY=0;entryX=0;entryY=0.5;" mermaidBaseValue="" id="LRxd4neYuS63YanCZEAL-80">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-28" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);exitX=0.58;exitY=0;entryX=0;entryY=0.5;" target="LRxd4neYuS63YanCZEAL-36">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="6016" y="166" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
        <UserObject label="product documents" mermaidId="e:BuildIndex-&gt;Chroma#0" mermaidBaseStyle="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.57;exitY=1;entryX=0;entryY=0.63;" mermaidBaseValue="product documents" id="LRxd4neYuS63YanCZEAL-81">
          <mxCell edge="1" parent="Ff3BhUqmqREbP4-li50w-0" source="LRxd4neYuS63YanCZEAL-36" style="curved=1;startArrow=none;endArrow=block;endSize=7;strokeColor=light-dark(#333333,#cccccc);html=1;fontSize=16;labelBackgroundColor=light-dark(#E8E8E88D,#2a2a2a8D);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);exitX=0.57;exitY=1;entryX=0;entryY=0.63;" target="LRxd4neYuS63YanCZEAL-29">
            <mxGeometry relative="1" as="geometry">
              <Array as="points">
                <mxPoint x="6466" y="615" />
              </Array>
            </mxGeometry>
          </mxCell>
        </UserObject>
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>

```

The Redis cache is optional and only used for the first message in a chat session. Conversation history and preferences are held in server memory and are lost when the backend restarts. Chroma is used only when a recommendation includes descriptive needs that benefit from semantic search.
