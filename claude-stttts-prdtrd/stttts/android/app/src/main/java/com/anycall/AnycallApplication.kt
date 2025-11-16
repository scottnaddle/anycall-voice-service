package com.anycall

import android.app.Application
import dagger.hilt.android.HiltAndroidApp

/**
 * Anycall Voice Service Application
 * Main application class for dependency injection setup
 */
@HiltAndroidApp
class AnycallApplication : Application() {

    override fun onCreate() {
        super.onCreate()

        // Initialize application-level services
        initializeServices()
    }

    private fun initializeServices() {
        // Initialize logging
        // Initialize crash reporting
        // Initialize analytics (with user consent)
        // Initialize accessibility services
    }
}