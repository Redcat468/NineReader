package app.ninereader.data

import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.Query
import retrofit2.http.Url
import java.util.concurrent.TimeUnit

interface NineApi {
    @GET suspend fun info(@Url url: String): ServerInfo
    @POST suspend fun pair(@Url url: String, @Body body: PairRequest): PairResponse
    @GET("api/v1/sync") suspend fun sync(@Header("Authorization") auth: String, @Query("since") since: Long): SyncResponse
    @POST("api/v1/progress") suspend fun progress(@Header("Authorization") auth: String, @Body body: List<ProgressPush>): ProgressResponse
    @POST("api/v1/series/{uuid}/stop") suspend fun stopReading(@Header("Authorization") auth: String, @retrofit2.http.Path("uuid") uuid: String, @Body body: StopPush): StopResponse
    @GET("api/v1/app/latest") suspend fun latestApp(): AppVersion
    @GET("api/v1/users") suspend fun users(@Header("Authorization") device: String): List<UserProfile>
    @POST("api/v1/login") suspend fun login(@Header("Authorization") device: String, @Body body: LoginRequest): LoginResponse
    @POST("api/v1/logout") suspend fun logout(@Header("Authorization") session: String): retrofit2.Response<Unit>
}

object Http {
    val client: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(4, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .retryOnConnectionFailure(true)
        .build()

    /** Client pour les gros fichiers (pas de délai de lecture global). */
    val downloads: OkHttpClient = client.newBuilder().readTimeout(2, TimeUnit.MINUTES).build()

    fun api(baseUrl: String): NineApi = Retrofit.Builder()
        .baseUrl(baseUrl.trimEnd('/') + "/")
        .client(client)
        .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
        .build()
        .create(NineApi::class.java)
}

fun bearer(token: String) = "Bearer $token"

/** Message d'erreur lisible renvoyé par le serveur (JSON {error, remaining, retry}). */
fun retrofit2.HttpException.apiError(): ApiError =
    runCatching { json.decodeFromString<ApiError>(response()?.errorBody()?.string() ?: "") }.getOrDefault(ApiError())
